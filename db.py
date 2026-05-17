from __future__ import annotations

import json
import os
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Iterable

import pandas as pd
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import OperationalError

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover
    load_dotenv = None

INPUT_SCHEMA = "input"
OUTPUT_SCHEMA = "output"
STRATEGY_SCHEMA = "strategy"
BOTCHAT_SCHEMA = "botchat"
EMBEDDING_SCHEMA = "embedding"


@dataclass(slots=True)
class SavedArtifacts:
    batch_id: int
    raw_table: str
    clean_table: str
    model_table: str
    details_table: str
    strategy_table: str
    export_dir: str


class DatabaseManager:
    def __init__(self, database_url: str | None = None, export_root: str = "exports") -> None:
        if load_dotenv is not None:
            load_dotenv()
        self.database_url = database_url or os.getenv("DATABASE_URL")
        if not self.database_url:
            raise ValueError("DATABASE_URL environment variable is missing. Please set it in your .env file.")
        self.engine = create_engine(self.database_url, future=True)
        self.export_root = Path(export_root)
        self.export_root.mkdir(parents=True, exist_ok=True)
        self.is_postgres = self.engine.dialect.name.startswith("postgres")
        self._bootstrap()

    def _bootstrap(self) -> None:
        try:
            if self.is_postgres:
                for schema in (INPUT_SCHEMA, OUTPUT_SCHEMA, STRATEGY_SCHEMA, BOTCHAT_SCHEMA, EMBEDDING_SCHEMA):
                    with self.engine.begin() as connection:
                        connection.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{schema}"'))
        except OperationalError as exc:
            raise RuntimeError(
                "Không kết nối được database. "
                f"DATABASE_URL hiện tại là '{self.database_url}'. "
                "Vui lòng kiểm tra lại cấu hình DATABASE_URL trong file .env."
            ) from exc

    def _physical_table_name(self, schema: str, table_name: str) -> tuple[str | None, str]:
        if self.is_postgres:
            return schema, table_name
        return None, f"{schema}__{table_name}"

    def _to_sql(self, dataframe: pd.DataFrame, schema: str, table_name: str, if_exists: str = "append") -> None:
        """Ghi dataframe vào database.

        if_exists:
            'append'  – thêm vào table đã có (hoặc tạo mới nếu chưa có)
            'replace' – chỉ dùng cho trường hợp cần ghi đè (hiện không dùng)
        """
        target_schema, physical_name = self._physical_table_name(schema, table_name)

        if self.is_postgres and if_exists == "append":
            # Khi table chưa tồn tại, xoá composite type mồ côi (rác từ
            # transaction thất bại trước) để tránh lỗi pg_type UniqueViolation.
            # KHÔNG đụng đến table nào đang có data.
            inspector = inspect(self.engine)
            if not inspector.has_table(physical_name, schema=target_schema):
                with self.engine.begin() as conn:
                    conn.execute(
                        text(f'DROP TYPE IF EXISTS "{target_schema}"."{physical_name}" CASCADE')
                    )

        dataframe.to_sql(
            physical_name,
            self.engine,
            schema=target_schema,
            if_exists=if_exists,
            index=False,
        )

    def _list_tables(self, schema: str) -> list[str]:
        inspector = inspect(self.engine)
        if self.is_postgres:
            return inspector.get_table_names(schema=schema)
        prefix = f"{schema}__"
        return [
            table[len(prefix):]
            for table in inspector.get_table_names()
            if table.startswith(prefix)
        ]

    def next_batch_id(self) -> int:
        numeric_tables = [int(name) for name in self._list_tables(INPUT_SCHEMA) if name.isdigit()]
        return max(numeric_tables, default=0) + 1

    def next_chat_session_id(self) -> int:
        numeric_tables = [int(name) for name in self._list_tables(BOTCHAT_SCHEMA) if name.isdigit()]
        return max(numeric_tables, default=0) + 1

    def save_input_batch(self, batch_id: int, raw_df: pd.DataFrame, clean_df: pd.DataFrame) -> tuple[str, str]:
        """Mỗi batch_id là duy nhất → luôn tạo table mới, không ghi đè."""
        raw_table = str(batch_id)
        clean_table = f"{batch_id}_CLEAN"
        self._to_sql(raw_df, INPUT_SCHEMA, raw_table, if_exists="append")
        self._to_sql(clean_df, INPUT_SCHEMA, clean_table, if_exists="append")
        return raw_table, clean_table

    def save_output_batch(
        self,
        batch_id: int,
        model_df: pd.DataFrame,
        details_df: pd.DataFrame,
        strategy_df: pd.DataFrame,
    ) -> SavedArtifacts:
        model_table = str(batch_id)
        details_table = f"{batch_id}_DETAILS"
        strategy_table = str(batch_id)
        # Mỗi batch_id là duy nhất → luôn tạo table mới, không ghi đè
        self._to_sql(model_df, OUTPUT_SCHEMA, model_table, if_exists="append")
        self._to_sql(details_df, OUTPUT_SCHEMA, details_table, if_exists="append")
        self._to_sql(strategy_df, STRATEGY_SCHEMA, strategy_table, if_exists="append")

        export_dir = self.export_root / str(batch_id)
        export_dir.mkdir(parents=True, exist_ok=True)
        model_df.to_csv(export_dir / "model.csv", index=False, encoding="utf-8-sig")
        details_df.to_csv(export_dir / "details.csv", index=False, encoding="utf-8-sig")
        strategy_df.to_csv(export_dir / "strategy.csv", index=False, encoding="utf-8-sig")

        return SavedArtifacts(
            batch_id=batch_id,
            raw_table=str(batch_id),
            clean_table=f"{batch_id}_CLEAN",
            model_table=model_table,
            details_table=details_table,
            strategy_table=strategy_table,
            export_dir=str(export_dir),
        )

    def update_strategy(self, cluster_id: str, shortterm: str, longterm: str) -> None:
        """Cập nhật chiến lược trực tiếp vào DB cho batch mới nhất và file CSV"""
        tables = [name for name in self._list_tables(STRATEGY_SCHEMA) if name.isdigit()]
        if not tables:
            return
        latest_batch = str(max(int(t) for t in tables))
        schema, physical_table = self._physical_table_name(STRATEGY_SCHEMA, latest_batch)
        
        if self.is_postgres:
            with self.engine.begin() as conn:
                conn.execute(
                    text(f'''
                        UPDATE "{schema}"."{physical_table}"
                        SET shortterm = :st, longterm = :lt
                        WHERE CAST("clusterId" AS TEXT) = :cid
                    '''),
                    {"st": shortterm, "lt": longterm, "cid": cluster_id}
                )
        else:
            with self.engine.begin() as conn:
                conn.execute(
                    text(f'''
                        UPDATE "{physical_table}"
                        SET shortterm = :st, longterm = :lt
                        WHERE CAST("clusterId" AS TEXT) = :cid
                    '''),
                    {"st": shortterm, "lt": longterm, "cid": cluster_id}
                )
        
        csv_path = self.export_root / latest_batch / "strategy.csv"
        if csv_path.exists():
            df = pd.read_csv(csv_path)
            df.loc[df['clusterId'].astype(str) == str(cluster_id), 'shortterm'] = shortterm
            df.loc[df['clusterId'].astype(str) == str(cluster_id), 'longterm'] = longterm
            df.to_csv(csv_path, index=False, encoding="utf-8-sig")

    def update_strategy_embedding(self, cluster_id: str, new_content: str, new_vector: list[float]) -> None:
        """Cập nhật embedding vector khi chiến lược bị thay đổi"""
        tables_emb = [name for name in self._list_tables(EMBEDDING_SCHEMA) if name.isdigit()]
        tables_strat = [name for name in self._list_tables(STRATEGY_SCHEMA) if name.isdigit()]
        if not tables_emb or not tables_strat:
            return
        latest_batch = int(max(int(t) for t in tables_strat))
        vec_json = json.dumps(new_vector)
        
        for cluster_count_table in tables_emb:
            schema, physical_table = self._physical_table_name(EMBEDDING_SCHEMA, cluster_count_table)
            query = f'''
                UPDATE "{schema}"."{physical_table}"
                SET content = :content, vector = :vec
                WHERE batch_id = :batch AND "cluster_id" = :cid AND content_type = 'strategy'
            ''' if self.is_postgres else f'''
                UPDATE "{physical_table}"
                SET content = :content, vector = :vec
                WHERE batch_id = :batch AND "cluster_id" = :cid AND content_type = 'strategy'
            '''
            with self.engine.begin() as conn:
                conn.execute(
                    text(query),
                    {"content": new_content, "vec": vec_json, "batch": latest_batch, "cid": int(cluster_id)}
                )

    def create_chat_session(self, session_id: int | None = None) -> str:
        actual_id = session_id or self.next_chat_session_id()
        table_name = str(actual_id)
        chat_df = pd.DataFrame(columns=["ask", "answer", "created_at"])
        self._to_sql(chat_df, BOTCHAT_SCHEMA, table_name, if_exists="append")
        return table_name

    def append_chat(self, session_id: str, ask: str, answer: str) -> None:
        payload = pd.DataFrame(
            [{"ask": ask, "answer": answer, "created_at": datetime.utcnow().isoformat()}]
        )
        self._to_sql(payload, BOTCHAT_SCHEMA, session_id, if_exists="append")

    def get_recent_chat_history(self, session_id: str, limit: int = 5) -> str:
        """Lấy ngữ cảnh lịch sử trò chuyện mới nhất từ session này"""
        logical_schema, physical_table = self._physical_table_name(BOTCHAT_SCHEMA, session_id)
        inspector = inspect(self.engine)
        if not inspector.has_table(physical_table, schema=logical_schema):
            return "Chưa có lịch sử trò chuyện."
            
        if self.is_postgres:
            query = text(f'SELECT "ask", "answer" FROM "{logical_schema}"."{physical_table}" ORDER BY "created_at" DESC LIMIT :limit')
        else:
            query = text(f'SELECT "ask", "answer" FROM "{physical_table}" ORDER BY "created_at" DESC LIMIT :limit')
            
        try:
            with self.engine.begin() as conn:
                res = conn.execute(query, {"limit": limit}).fetchall()
                if not res: return "Chưa có lịch sử trò chuyện."
                
                # Sắp xếp lại lấy cũ đến mới
                history_text = ""
                for idx, row in enumerate(reversed(res)):
                    history_text += f"\nLượt {idx}:\n- Người dùng: {row.ask}\n- AI Chatbot: {row.answer}\n"
                return history_text.strip()
        except Exception:
            return "Chưa có lịch sử trò chuyện."

    def save_embeddings(self, cluster_count: int, rows: Iterable[dict]) -> str:
        table_name = str(cluster_count)
        frame = pd.DataFrame(list(rows))
        if frame.empty:
            return table_name
        frame["vector"] = frame["vector"].apply(json.dumps)
        self._to_sql(frame, EMBEDDING_SCHEMA, table_name, if_exists="append")
        return table_name

    def load_embeddings(self, cluster_count: int | None = None) -> pd.DataFrame:
        inspector = inspect(self.engine)
        logical_tables = [str(cluster_count)] if cluster_count is not None else self._list_tables(EMBEDDING_SCHEMA)
        frames: list[pd.DataFrame] = []

        for logical_table in logical_tables:
            schema, physical_table = self._physical_table_name(EMBEDDING_SCHEMA, logical_table)
            if not inspector.has_table(physical_table, schema=schema):
                continue
            if self.is_postgres:
                query = text(f'SELECT * FROM "{schema}"."{physical_table}"')
            else:
                query = text(f'SELECT * FROM "{physical_table}"')
            frame = pd.read_sql_query(query, self.engine)
            frame["vector"] = frame["vector"].apply(json.loads)
            frames.append(frame)

        if not frames:
            return pd.DataFrame()
        return pd.concat(frames, ignore_index=True)

    def load_historical_cluster_profiles(self, cluster_count: int, feature_columns: list[str]) -> pd.DataFrame:
        candidate_tables = [name for name in self._list_tables(OUTPUT_SCHEMA) if name.isdigit()]
        frames: list[pd.DataFrame] = []

        for table_name in candidate_tables:
            model_df = self._read_table(OUTPUT_SCHEMA, table_name)
            if model_df.empty:
                continue
            if "clusterId" not in model_df.columns:
                continue
            if model_df["clusterId"].nunique() != cluster_count:
                continue
            available_columns = [column for column in feature_columns if column in model_df.columns]
            if len(available_columns) != len(feature_columns):
                continue
            frames.append(model_df[available_columns].copy())

        if not frames:
            return pd.DataFrame(columns=feature_columns)
        return pd.concat(frames, ignore_index=True)

    def embedding_learning_context(self, cluster_count: int, limit: int = 24) -> list[str]:
        frame = self.load_embeddings(cluster_count=cluster_count)
        if frame.empty:
            return []
        frame = frame.sort_values(by=["batch_id", "cluster_id"], ascending=[False, True])
        return frame["content"].head(limit).tolist()

    def strategy_learning_context(self, limit: int = 24) -> list[str]:
        tables = [name for name in self._list_tables(STRATEGY_SCHEMA) if name.isdigit()]
        contexts: list[str] = []
        for table_name in sorted(tables, key=int, reverse=True):
            frame = self._read_table(STRATEGY_SCHEMA, table_name)
            if frame.empty:
                continue
            for _, row in frame.iterrows():
                contexts.append(
                    f"Batch {table_name} | Cụm {row.get('clusterId')} | Tên cụm {row.get('clusterName')} | "
                    f"Ngắn hạn: {row.get('shortterm')} | Trung hạn: {row.get('mediumterm')} | "
                    f"Dài hạn: {row.get('longterm')}"
                )
                if len(contexts) >= limit:
                    return contexts
        return contexts

    def output_learning_context(self, cluster_count: int | None = None, limit: int = 24) -> list[str]:
        tables = [name for name in self._list_tables(OUTPUT_SCHEMA) if name.isdigit()]
        contexts: list[str] = []
        for table_name in sorted(tables, key=int, reverse=True):
            frame = self._read_table(OUTPUT_SCHEMA, table_name)
            if frame.empty or "clusterId" not in frame.columns:
                continue
            if cluster_count is not None and frame["clusterId"].nunique() != cluster_count:
                continue
            grouped = frame.groupby("clusterId", dropna=False).size().rename("customer_count").reset_index()
            for _, row in grouped.iterrows():
                contexts.append(
                    f"Batch {table_name} | Cụm {row.get('clusterId')} | Số khách {row.get('customer_count')}"
                )
                if len(contexts) >= limit:
                    return contexts
        return contexts

    def _read_table(self, schema: str, table_name: str) -> pd.DataFrame:
        inspector = inspect(self.engine)
        logical_schema, physical_table = self._physical_table_name(schema, table_name)
        if not inspector.has_table(physical_table, schema=logical_schema):
            return pd.DataFrame()
        if self.is_postgres:
            query = text(f'SELECT * FROM "{logical_schema}"."{physical_table}"')
        else:
            query = text(f'SELECT * FROM "{physical_table}"')
        return pd.read_sql_query(query, self.engine)
