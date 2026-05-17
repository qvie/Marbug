from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path
from typing import Any

import pandas as pd

from AI import MarketingAIService
from chatbot import MarketingChatbot
from data import DataProcessor
from db import DatabaseManager
from model import IncrementalKMeansSegmenter


def load_dataframe(file_path: str) -> pd.DataFrame:
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"Khong tim thay file: {file_path}")
    if path.suffix.lower() == ".csv":
        return pd.read_csv(path)
    if path.suffix.lower() in {".xlsx", ".xls"}:
        return pd.read_excel(path)
    raise ValueError("Chi ho tro file CSV hoac Excel.")


def run_pipeline(file_path: str, k: int, feature_columns: list[str] | None, export_root: str) -> dict[str, Any]:
    db_manager = DatabaseManager(export_root=export_root)
    data_processor = DataProcessor()
    segmenter = IncrementalKMeansSegmenter()
    ai_service = MarketingAIService()

    prepared = data_processor.prepare_from_csv(file_path, feature_columns)
    batch_id = db_manager.next_batch_id()
    raw_table, clean_table = db_manager.save_input_batch(batch_id, prepared.raw_df, prepared.clean_df)

    historical_profiles = pd.DataFrame(columns=prepared.feature_columns)
    if k >= 2:
        historical_profiles = db_manager.load_historical_cluster_profiles(k, prepared.feature_columns)

    result = segmenter.fit_predict(
        prepared.clean_df,
        prepared.feature_df,
        requested_k=k,
        historical_profiles=historical_profiles,
        model_dir=export_root,
    )
    learned_context = db_manager.embedding_learning_context(result.cluster_count)
    model_df, details_df, strategy_df = ai_service.enrich_clusters(
        result.working_df,
        prepared.reference_date,
        learned_context=learned_context,
    )

    saved = db_manager.save_output_batch(batch_id, model_df, details_df, strategy_df)
    embedding_rows = ai_service.build_embedding_rows(
        batch_id=batch_id,
        cluster_count=result.cluster_count,
        model_df=model_df,
        details_df=details_df,
        strategy_df=strategy_df,
    )
    embedding_table = db_manager.save_embeddings(result.cluster_count, embedding_rows)

    return {
        "batch_id": batch_id,
        "cluster_count": result.cluster_count,
        "input_tables": {"raw": raw_table, "clean": clean_table},
        "output_tables": {
            "model": saved.model_table,
            "details": saved.details_table,
            "strategy": saved.strategy_table,
        },
        "embedding_table": embedding_table,
        "metrics": result.metrics,
        "feature_columns": result.feature_columns,
        "fixed_input_columns": [
            "CustomerID",
            "TotalQuantity",
            "TotalPrice",
            "NumInvoices",
            "Frequency",
        ],
        "historical_profiles_used": int(len(historical_profiles)),
        "historical_embedding_context_used": int(len(learned_context)),
        "exports": {
            "model_csv": f"{saved.export_dir}/model.csv",
            "details_csv": f"{saved.export_dir}/details.csv",
            "strategy_csv": f"{saved.export_dir}/strategy.csv",
        },
    }


def run_chat(question: str, cluster_count: int | None, session_id: str | None) -> dict[str, Any]:
    db_manager = DatabaseManager()
    ai_service = MarketingAIService()
    chatbot = MarketingChatbot(db_manager=db_manager, ai_service=ai_service)
    response = chatbot.ask(question=question, session_id=session_id, cluster_count=cluster_count)
    return asdict(response)


def interactive_chat(cluster_count: int | None, session_id: str | None) -> None:
    db_manager = DatabaseManager()
    ai_service = MarketingAIService()
    chatbot = MarketingChatbot(db_manager=db_manager, ai_service=ai_service)
    actual_session_id = session_id or chatbot.create_session()
    print(f"Chat session: {actual_session_id}")
    print("Nhap 'exit' de thoat.")
    while True:
        question = input("marketing> ").strip()
        if not question:
            continue
        if question.lower() in {"exit", "quit"}:
            break
        response = chatbot.ask(question=question, session_id=actual_session_id, cluster_count=cluster_count)
        print(response.answer)


def agent_info() -> dict[str, Any]:
    ai_service = MarketingAIService()
    metadata = ai_service.agent_metadata()
    return {
        **asdict(metadata),
        "origin": "Tôi là một chuyên gia về marketing, hãy cho tôi vấn đề của bạn.",
        "scope": "AI chỉ xử lý các yêu cầu trong phạm vi marketing và không đi quá xa khỏi chủ đề này.",
        "schema_access": [
            "embedding: học các cụm cũ theo tên bảng số cụm",
            "output: đọc kết quả model cũ để hiệu chỉnh cách hiểu cụm",
            "strategy: đọc chiến lược cũ để tối ưu tư vấn và cập nhật khuyến nghị",
        ],
        "learning_source": "AI agent học thêm từ schema embedding, output và strategy; mô hình phân cụm incremental cũng học lại dữ liệu cũ theo từng số cụm để tăng độ chính xác.",
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Marketing segmentation terminal pipeline")
    subparsers = parser.add_subparsers(dest="command", required=True)

    run_parser = subparsers.add_parser("run", help="Chay pipeline phan cum va sinh output")
    run_parser.add_argument("--file", required=True, help="Duong dan file CSV/XLSX input")
    run_parser.add_argument("--k", type=int, default=0, help="So cum. 0 de tu dong tim, hoac >=2")
    run_parser.add_argument(
        "--features",
        default="",
        help="Tuy chon. Mac dinh he thong dung 4 cot so co dinh: TotalQuantity, TotalPrice, NumInvoices, Frequency. Khong duoc dua CustomerID vao.",
    )
    run_parser.add_argument("--export-root", default="exports", help="Thu muc luu file output")

    chat_parser = subparsers.add_parser("chat", help="Hoi dap marketing 1 cau tren terminal")
    chat_parser.add_argument("--question", required=True, help="Cau hoi marketing")
    chat_parser.add_argument("--cluster-count", type=int, default=None, help="Chi truy hoi bang embedding theo so cum nay")
    chat_parser.add_argument("--session-id", default=None, help="Session botchat co san")

    shell_parser = subparsers.add_parser("chat-shell", help="Mo terminal chat marketing lien tuc")
    shell_parser.add_argument("--cluster-count", type=int, default=None)
    shell_parser.add_argument("--session-id", default=None)

    subparsers.add_parser("agent-info", help="Xem thong tin AI agent")
    return parser


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = build_parser()
    args = parser.parse_args()

    if args.command == "run":
        feature_columns = [item.strip() for item in args.features.split(",") if item.strip()] or None
        result = run_pipeline(args.file, args.k, feature_columns, args.export_root)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return

    if args.command == "chat":
        result = run_chat(args.question, args.cluster_count, args.session_id)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return

    if args.command == "chat-shell":
        interactive_chat(args.cluster_count, args.session_id)
        return

    if args.command == "agent-info":
        print(json.dumps(agent_info(), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
