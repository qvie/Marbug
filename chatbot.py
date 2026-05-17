from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

try:
    from langchain_core.documents import Document
except ImportError:  # pragma: no cover
    @dataclass(slots=True)
    class Document:
        page_content: str
        metadata: dict

from AI import MarketingAIService
from db import DatabaseManager


@dataclass(slots=True)
class ChatResponse:
    session_id: str
    answer: str
    retrieved_documents: list[str]


class MarketingChatbot:
    def __init__(self, db_manager: DatabaseManager, ai_service: MarketingAIService) -> None:
        self.db_manager = db_manager
        self.ai_service = ai_service

    def create_session(self) -> str:
        return self.db_manager.create_chat_session()

    def ask(self, question: str, session_id: str | None = None, cluster_count: int | None = None) -> ChatResponse:
        actual_session_id = session_id or self.db_manager.create_chat_session()
        embeddings_df = self.db_manager.load_embeddings(cluster_count=cluster_count)
        if embeddings_df.empty:
            answer = "Chưa có dữ liệu embedding để trả lời. Hãy chạy pipeline phân cụm trước."
            self.db_manager.append_chat(actual_session_id, question, answer)
            return ChatResponse(session_id=actual_session_id, answer=answer, retrieved_documents=[])

        docs = self._retrieve(question, embeddings_df)
        docs.extend(self._load_schema_docs(cluster_count))
        
        chat_history = self.db_manager.get_recent_chat_history(actual_session_id, limit=4)
        answer = self.ai_service.answer_marketing_question(question, docs, chat_history=chat_history)
        
        self.db_manager.append_chat(actual_session_id, question, answer)
        return ChatResponse(
            session_id=actual_session_id,
            answer=answer,
            retrieved_documents=[document.page_content for document in docs],
        )

    def _retrieve(self, question: str, embeddings_df: pd.DataFrame, top_k: int = 6) -> list[Document]:
        query_vector = np.array(self.ai_service._embedding_backend().embed_query(question))
        
        # Lọc các vector cùng số chiều (tránh va chạm Hash 64-dim cũ và OpenAI 1536-dim mới)
        valid_dim = len(query_vector)
        valid_df = embeddings_df[embeddings_df["vector"].apply(lambda x: len(x) == valid_dim)].copy()
        
        if valid_df.empty:
            return []
            
        vectors = np.vstack(valid_df["vector"].apply(np.array).to_list())
        scores = vectors @ query_vector
        ranked = valid_df.assign(score=scores).sort_values("score", ascending=False).head(top_k)
        return [
            Document(
                page_content=row["content"],
                metadata={
                    "batch_id": row.get("batch_id"),
                    "cluster_id": row.get("cluster_id"),
                    "content_type": row.get("content_type"),
                    "score": row.get("score"),
                },
            )
            for _, row in ranked.iterrows()
        ]

    def _load_schema_docs(self, cluster_count: int | None) -> list[Document]:
        output_context = self.db_manager.output_learning_context(cluster_count=cluster_count, limit=6)
        strategy_context = self.db_manager.strategy_learning_context(limit=6)
        return [
            Document(page_content=item, metadata={"content_type": "schema_context"})
            for item in [*output_context, *strategy_context]
        ]
