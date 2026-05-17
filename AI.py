from __future__ import annotations

import hashlib
import json
import os
import re
from dataclasses import dataclass
from datetime import datetime

import numpy as np
import pandas as pd

try:
    from langchain_core.documents import Document
    from langchain_core.embeddings import Embeddings
    from langchain_core.output_parsers import JsonOutputParser, StrOutputParser
    from langchain_core.prompts import ChatPromptTemplate
except ImportError:  # pragma: no cover
    Document = None
    Embeddings = object
    JsonOutputParser = None
    StrOutputParser = None
    ChatPromptTemplate = None

try:
    from langchain_openai import ChatOpenAI, OpenAIEmbeddings
except ImportError:  # pragma: no cover
    ChatOpenAI = None
    OpenAIEmbeddings = None


FEATURE_COLUMNS = ["TotalQuantity", "TotalPrice", "NumInvoices", "Frequency", "Recency"]


@dataclass(slots=True)
class AgentMetadata:
    name: str
    provider: str
    model_family: str
    framework: str
    requires_api_key: bool
    supported_models: list[str]
    supported_skills: list[str]


class HashEmbeddings(Embeddings):
    def __init__(self, dimensions: int = 64) -> None:
        self.dimensions = dimensions

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._embed(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._embed(text)

    def _embed(self, text: str) -> list[float]:
        vec = np.zeros(self.dimensions, dtype=float)
        for token in text.lower().split():
            digest = hashlib.sha256(token.encode()).digest()
            vec[digest[0] % self.dimensions] += 1.0
        norm = np.linalg.norm(vec)
        if norm > 0:
            vec /= norm
        return vec.tolist()


def _normalize_bullets(text: str) -> str:
    """Chuẩn hoá thành dạng bullet '- item'."""
    if not text:
        return ""
    t = text.replace("\r\n", "\n").replace("\r", "\n").strip()
    lines = [ln.strip() for ln in t.split("\n") if ln.strip()]
    items = []
    for ln in lines:
        ln = re.sub(r"^[\-\u2013\u2014\*\u2022\s]+", "", ln)
        ln = re.sub(r"^\(?\d+\)?[.)]\s*", "", ln).strip()
        if ln:
            items.append(ln)
    if not items:
        sents = re.split(r"(?<=[\.\?!])\s+", t)
        items = [s.strip() for s in sents if len(s.strip()) > 20]
    return "\n".join(f"- {it}" for it in items) if items else t


def _name_fallback(desc_text: str, idx: int) -> str:
    """Đặt tên cụm bằng heuristic dựa trên mô tả feature."""
    mapping = {
        "totalquantity": ("mua nhiều", "mua ít"),
        "totalprice":    ("chi tiêu lớn", "chi tiêu thấp"),
        "numinvoices":   ("đặt hàng thường xuyên", "ít hóa đơn"),
        "frequency":     ("mua đều đặn", "không thường xuyên"),
        "recency":       ("mua gần đây", "lâu chưa mua"),
    }
    parts = [p.strip() for p in re.split(r"[;,]", desc_text) if p.strip()]
    tokens: list[str] = []
    for p in parts:
        low = p.lower()
        for key, (high_lbl, low_lbl) in mapping.items():
            if key in low:
                tokens.append(high_lbl if ("cao" in low or "nhiều" in low or "lớn" in low) else low_lbl)
                break
    name = " ".join(tokens[:3]) if tokens else f"Nhóm {idx}"
    return f"Khách hàng {name}".strip()[:80]


def _desc_from_profile(profile: dict, feature_cols: list[str], global_means: dict) -> str:
    """Sinh mô tả ngắn từ profile trung bình cụm so với tổng thể."""
    parts = []
    for f in feature_cols:
        val  = profile.get(f, 0)
        mean = global_means.get(f, val or 1)
        if val >= mean * 1.25:
            parts.append(f"{f} cao")
        elif val <= mean * 0.75:
            parts.append(f"{f} thấp")
        else:
            parts.append(f"{f} trung bình")
    return ", ".join(parts)


class MarketingAIService:
    def __init__(
        self,
        model_name: str | None = None,
        embedding_model: str | None = None,
        temperature: float = 0.3,
    ) -> None:
        self.model_name      = model_name      or os.getenv("OPENAI_MODEL", "gpt-4o-mini")
        self.embedding_model = embedding_model or os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small")
        self.temperature     = temperature
        self.api_key         = os.getenv("OPENAI_API_KEY", "")

    def agent_metadata(self) -> AgentMetadata:
        return AgentMetadata(
            name="Marketing AI Agent",
            provider="OpenAI",
            model_family=self.model_name,
            framework="LangChain",
            requires_api_key=not bool(self.api_key),
            supported_models=["gpt-4o-mini", "gpt-4.1", "heuristic-fallback"],
            supported_skills=[
                "đặt tên cụm thông minh",
                "mô tả hành vi khách hàng",
                "chiến lược ngắn hạn & dài hạn",
                "khuyến mãi theo dịp lễ",
                "hỏi đáp marketing giới hạn miền",
            ],
        )

    # ------------------------------------------------------------------
    # enrich_clusters — entry point từ main.py
    # ------------------------------------------------------------------

    def enrich_clusters(
        self,
        working_df: pd.DataFrame,
        reference_date: datetime,
        learned_context: list[str] | None = None,
    ) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
        feature_cols  = [c for c in FEATURE_COLUMNS if c in working_df.columns]
        holiday_ctx   = self._upcoming_holidays(reference_date)
        learned_ctx   = learned_context or []
        global_means  = working_df[feature_cols].mean().to_dict()
        summary_df    = working_df.groupby("clusterId")[feature_cols].mean()

        # Mô tả ban đầu để làm dữ liệu đầu vào cho LLM / fallback
        init_desc: dict[int, str] = {
            int(cid): _desc_from_profile(row.to_dict(), feature_cols, global_means)
            for cid, row in summary_df.iterrows()
        }

        if self.api_key and ChatOpenAI is not None and ChatPromptTemplate is not None:
            details_df, strategy_df = self._enrich_with_llm(
                working_df, summary_df, feature_cols, global_means,
                init_desc, holiday_ctx, reference_date, learned_ctx,
            )
        else:
            details_df, strategy_df = self._fallback_enrichment(
                working_df, summary_df, feature_cols, global_means,
                init_desc, holiday_ctx, reference_date, learned_ctx,
            )

        model_df = working_df[["CustomerID"] + feature_cols + ["clusterId"]].copy()
        return model_df, details_df, strategy_df

    # ------------------------------------------------------------------
    # LLM enrichment (OpenAI)
    # ------------------------------------------------------------------

    def _enrich_with_llm(
        self,
        working_df: pd.DataFrame,
        summary_df: pd.DataFrame,
        feature_cols: list[str],
        global_means: dict,
        init_desc: dict[int, str],
        holiday_ctx: list[dict],
        reference_date: datetime,
        learned_ctx: list[str],
    ) -> tuple[pd.DataFrame, pd.DataFrame]:
        cluster_payload = [
            {
                "cluster_id":  int(cid),
                "description": init_desc[int(cid)],
                "avg_profile": row.to_dict(),
                "size":        int((working_df["clusterId"] == cid).sum()),
            }
            for cid, row in summary_df.iterrows()
        ]

        system_msg = (
            "Bạn là CHUYÊN GIA CHIẾN LƯỢC MARKETING với 15 năm kinh nghiệm phân tích hành vi khách hàng.\n\n"
            "NHIỆM VỤ: Phân tích từng cụm khách hàng và sinh đầy đủ 5 trường sau:\n"
            "  - clusterId: (số nguyên, giữ nguyên)\n"
            "  - clusterName: Tên cụm bắt đầu bằng 'Khách hàng', 3–6 từ, đọc là hiểu ngay.\n"
            "    QUY TẮC SỐ 1 (BẮT BUỘC): TÊN CỦA TẤT CẢ CÁC CỤM PHẢI HOÀN TOÀN KHÁC NHAU. KHÔNG ĐƯỢC PHÉP ĐẶT TRÙNG TÊN HAY DÙNG LẠI TÊN CỦA CỤM KHÁC.\n"
            "    Hãy tập trung vào duy nhất 1 điểm khác biệt lớn nhất của từng cụm dựa vào dữ liệu (Vd: tần suất, số tiền, ngày mua) để đặt tên chống trùng.\n"
            "    Ví dụ: 'Khách hàng Trung thành', 'Khách hàng Ngủ đông', 'Khách hàng Mới', "
            "'Khách hàng VIP', 'Khách hàng Chuyên săn sale', 'Khách hàng Vãng lai'\n"
            "    QUY TẮC SỐ 2 (BẮT BUỘC): CHIẾN LƯỢC KINH DOANH CHO MỖI CỤM PHẢI ĐẶC TRƯNG, KHÔNG ĐƯỢC COPY PASTE (SAO CHÉP) TRÙNG LẶP NHAU GIỮA CÁC CỤM.\n"
            "  - clusterDescription: 1–2 câu ngắn, tối đa 40 từ, mô tả ai là cụm này\n"
            "  - shortterm: Chiến lược ngắn hạn (1–3 tháng), 3–5 bullet point cụ thể, có thời điểm và kênh, "
            f"lưu ý dịp lễ: {', '.join(h['name'] for h in holiday_ctx) or 'không có'}\n"
            "  - longterm: Chiến lược dài hạn (6–12 tháng), 3–5 bullet point chi tiết cho toàn năm\n\n"
            "Bối cảnh lịch sử (học từ các lần phân tích trước):\n"
            f"{chr(10).join(learned_ctx[-6:]) or 'Chưa có lịch sử'}\n\n"
            "Trả về JSON hợp lệ với key 'clusters' chứa array các object trên.\n"
            "Thuần tiếng Việt. Không giải thích thêm."
        )

        prompt = ChatPromptTemplate.from_messages([
            ("system", system_msg),
            ("human",
             "Ngày tham chiếu: {reference_date}\n"
             "Dữ liệu {n} cụm:\n{cluster_payload}"),
        ])

        chain   = prompt | self._chat_model() | JsonOutputParser()
        response = chain.invoke({
            "reference_date":   reference_date.strftime("%Y-%m-%d"),
            "n":                len(cluster_payload),
            "cluster_payload":  json.dumps(cluster_payload, ensure_ascii=False),
        })

        details_rows  = []
        strategy_rows = []
        processed_ids = set()

        for item in response.get("clusters", []):
            cid = int(item["clusterId"])
            processed_ids.add(cid)
            details_rows.append({
                "clusterId":          cid,
                "clusterName":        item.get("clusterName", _name_fallback(init_desc.get(cid, ""), cid)),
                "clusterDescription": item.get("clusterDescription", init_desc.get(cid, "")),
            })
            strategy_rows.append({
                "clusterId":   cid,
                "clusterName": item.get("clusterName", _name_fallback(init_desc.get(cid, ""), cid)),
                "shortterm":   _normalize_bullets(item.get("shortterm", "")),
                "longterm":    _normalize_bullets(item.get("longterm", "")),
            })

        # Fallback cho cụm LLM bỏ sót
        for cid in init_desc:
            if cid not in processed_ids:
                name = _name_fallback(init_desc[cid], cid)
                details_rows.append({
                    "clusterId": cid, "clusterName": name,
                    "clusterDescription": init_desc[cid],
                })
                strategy_rows.append({
                    "clusterId": cid, "clusterName": name,
                    **self._heuristic_strategy(
                        summary_df.loc[cid].to_dict() if cid in summary_df.index else {},
                        name, holiday_ctx, reference_date,
                    ),
                })

        return pd.DataFrame(details_rows), pd.DataFrame(strategy_rows)

    # ------------------------------------------------------------------
    # Heuristic fallback (không cần API key)
    # ------------------------------------------------------------------

    def _fallback_enrichment(
        self,
        working_df: pd.DataFrame,
        summary_df: pd.DataFrame,
        feature_cols: list[str],
        global_means: dict,
        init_desc: dict[int, str],
        holiday_ctx: list[dict],
        reference_date: datetime,
        learned_ctx: list[str],
    ) -> tuple[pd.DataFrame, pd.DataFrame]:
        learned_text = " ".join(learned_ctx).lower()
        details_rows: list[dict]  = []
        strategy_rows: list[dict] = []

        for cid in sorted(init_desc):
            profile = summary_df.loc[cid].to_dict() if cid in summary_df.index else {}
            name    = self._smart_cluster_name(profile, global_means, learned_text)
            desc    = self._cluster_description(profile, feature_cols, global_means)
            strat   = self._heuristic_strategy(profile, name, holiday_ctx, reference_date)

            details_rows.append({
                "clusterId": cid, "clusterName": name, "clusterDescription": desc,
            })
            strategy_rows.append({"clusterId": cid, "clusterName": name, **strat})

        return pd.DataFrame(details_rows), pd.DataFrame(strategy_rows)

    # ------------------------------------------------------------------
    # Chatbot
    # ------------------------------------------------------------------

    def answer_marketing_question(self, question: str, documents: list, chat_history: str = "") -> str:
        context = "\n\n".join(
            doc.page_content if hasattr(doc, "page_content") else str(doc)
            for doc in documents[:6]
        )
        skill = self._route_skill(question)

        chatbot_key = os.getenv("CHATBOT_API_KEY") or self.api_key
        chatbot_base = os.getenv("CHATBOT_BASE_URL")
        chatbot_model = os.getenv("CHATBOT_MODEL", self.model_name)

        if chatbot_key and ChatOpenAI is not None and ChatPromptTemplate is not None and StrOutputParser is not None:
            prompt = ChatPromptTemplate.from_messages([
                (
                    "system",
                    "Bạn là chuyên gia tư vấn chiến lược kinh doanh và AI chatbot thông minh. "
                    "Dưới đây là Lịch sử trò chuyện gần nhất của bạn và người dùng:\n"
                    "{chat_history}\n\n"
                    "Dưới đây là ngữ cảnh dữ liệu thô:\n{context}\n\n"
                    "QUY TRÌNH CHỈNH SỬA CHIẾN LƯỢC:\n"
                    "1. Khi người dùng muốn sửa chiến lược cho 1 cụm: CHƯA ĐƯỢC CHỈNH SỬA NGAY MÀ CHỈ LÀ ĐỀ XUẤT. Bạn hãy phân tích và đưa ra nội dung chiến lược ngắn hạn, dài hạn mới. Sau đó, BẮT BUỘC KẾT THÚC CÂU TRẢ LỜI CỦA BẠN BẰNG ĐÚNG MỘT CÂU NÀY: 'Nếu đồng ý với ý kiến của tôi xin hãy nhập chữ đồng ý, còn nếu không đồng ý vui lòng bỏ qua.'\n"
                    "2. NẾU NGƯỜI DÙNG PHẢN HỒI BẰNG TỪ 'đồng ý' (bạn tự nhận biết qua câu hỏi hiện tại hoặc Lịch sử trò chuyện): ĐÂY LÀ LÚC BẠN PHẢI LƯU THAY ĐỔI ĐÓ VÀO CSDL.\n"
                    "   Để hệ thống tự động lưu, bạn BẮT BUỘC in ra chuỗi CHÍNH XÁC NHƯ MẪU SAU (chứa JSON) ẩn bên trong câu trả lời:\n"
                    "   ###UPDATE_STRATEGY###{{\"clusterId\":\"<ID cụm>\",\"shortterm\":\"<Chiến lược ngắn hạn>\",\"longterm\":\"<Chiến lược dài hạn>\"}}###\n"
                    "   Lưu ý: ID cụm phải là số nguyên (ví dụ: '1'). Cú pháp JSON này phải nằm trần, không bị bọc bởi markdown block code (```json).\n"
                    "   Kèm theo đó, hãy phản hồi lại: 'Dạ, em đã lưu thành công chiến lược mới vào phần chiến lược rồi ạ!'"
                ),
                ("human", "Câu hỏi của tôi (hoặc xác nhận của tôi): {question}"),
            ])
            
            chat_kwargs = {
                "model": "qwen-turbo" if not chatbot_model else chatbot_model,
                "temperature": 0.7,
                "api_key": chatbot_key,
                "max_tokens": 1024
            }
            if chatbot_base:
                chat_kwargs["base_url"] = chatbot_base
                
            try:
                chat = ChatOpenAI(**chat_kwargs)
                chain = prompt | chat | StrOutputParser()
                response_text = chain.invoke({"question": question, "context": context, "skill": skill, "chat_history": chat_history})
                
                # Check for Auto Strategy Update request in AI's response
                import re
                import json
                from db import DatabaseManager
                from pathlib import Path
                match = re.search(r"###UPDATE_STRATEGY###(.*?)###", response_text, flags=re.DOTALL)
                if match:
                    try:
                        data = json.loads(match.group(1).replace('\n', '\\n'))
                        cluster_id = str(data.get("clusterId"))
                        shortterm = str(data.get("shortterm")).replace('\\n', '\n')
                        longterm = str(data.get("longterm")).replace('\\n', '\n')
                        
                        db_manager = DatabaseManager(export_root=str(Path("exports")))
                        db_manager.update_strategy(cluster_id, shortterm, longterm)
                        
                        response_text = response_text.replace(match.group(0), "").strip()
                    except Exception as e:
                        print(f"Lỗi khi ngầm auto-update strategy qua chatbot: {e}")
                
                return response_text
            except Exception as e:
                if "AccessDenied.Unpurchased" in str(e):
                    return (
                        f"[Lỗi DashScope]: API Key của bạn hợp lệ, nhưng tính năng AI chưa được bật cho model '{chatbot_model}'. "
                        "Vui lòng truy cập trang quản lý Alibaba Cloud DashScope -> Model Studio "
                        "để nhấp vào nút Enable/Purchase (Đăng ký dùng) cho model này.\n\n"
                        f"Trong lúc chờ, đây là dữ liệu thô phục vụ trả lời tạm thời:\n{context}", None
                    )
                return (f"[Lỗi Hệ Thống AI]: {str(e)[:100]}...\n\n"
                        f"Trả lời dự phòng (Dữ liệu thô):\n{context}", None)

        return (
            f"[Kỹ năng: {skill}]\n"
            f"Dựa trên dữ liệu đã phân tích:\n{context}\n\n"
            f"Gợi ý cho '{question}': tập trung vào chiến lược cá nhân hóa "
            "theo từng phân khúc, tối ưu kênh tiếp cận và thời điểm gửi thông điệp.", None
        )

    # ------------------------------------------------------------------
    # Embeddings
    # ------------------------------------------------------------------

    def build_embedding_rows(
        self,
        batch_id: int,
        cluster_count: int,
        model_df: pd.DataFrame,
        details_df: pd.DataFrame,
        strategy_df: pd.DataFrame,
    ) -> list[dict]:
        texts: list[str]    = []
        metadata: list[dict] = []

        detail_lookup = {int(r["clusterId"]): r for _, r in details_df.iterrows()}

        for cluster_id, grp in model_df.groupby("clusterId"):
            dr      = detail_lookup.get(int(cluster_id))
            content = (
                f"Batch {batch_id} cụm {int(cluster_id)} "
                f"tên: {dr['clusterName'] if dr is not None else 'N/A'}. "
                f"Số khách: {len(grp)}. "
                f"Đặc điểm TB: {json.dumps(grp.mean(numeric_only=True).to_dict(), ensure_ascii=False)}"
            )
            texts.append(content)
            metadata.append({
                "batch_id": batch_id, "cluster_count": cluster_count,
                "cluster_id": int(cluster_id), "content_type": "model", "content": content,
            })

        for _, row in strategy_df.iterrows():
            content = (
                f"Cụm {int(row['clusterId'])} - {row.get('clusterName', '')}: "
                f"Ngắn hạn: {row.get('shortterm', '')}. Dài hạn: {row.get('longterm', '')}."
            )
            texts.append(content)
            metadata.append({
                "batch_id": batch_id, "cluster_count": cluster_count,
                "cluster_id": int(row["clusterId"]), "content_type": "strategy", "content": content,
            })

        vectors = self._embedding_backend().embed_documents(texts)
        for item, vec in zip(metadata, vectors, strict=True):
            item["vector"] = vec
        return metadata

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _embedding_backend(self):
        if self.api_key and OpenAIEmbeddings is not None:
            return OpenAIEmbeddings(model=self.embedding_model)
        return HashEmbeddings()

    def _chat_model(self):
        return ChatOpenAI(model=self.model_name, temperature=self.temperature)

    def _smart_cluster_name(self, profile: dict, global_means: dict, learned_text: str = "") -> str:
        """Đặt tên cụm dựa trên so sánh profile với giá trị trung bình toàn bộ."""
        recency   = profile.get("Recency",        0)
        frequency = profile.get("Frequency",      0)
        price     = profile.get("TotalPrice",     0)
        invoices  = profile.get("NumInvoices",    0)

        mean_recency   = global_means.get("Recency",     recency   or 1)
        mean_frequency = global_means.get("Frequency",   frequency or 1)
        mean_price     = global_means.get("TotalPrice",  price     or 1)
        mean_invoices  = global_means.get("NumInvoices", invoices  or 1)

        # Học từ lịch sử embedding
        if learned_text:
            if "trung thành" in learned_text and recency < mean_recency * 0.5 and frequency > mean_frequency * 1.5:
                return "Khách hàng Trung thành"
            if "rời bỏ" in learned_text and recency > mean_recency * 2:
                return "Khách hàng Rời bỏ"

        # Phân loại theo profile thực tế
        high_value    = price     >= mean_price     * 1.5
        high_freq     = frequency >= mean_frequency * 1.5
        low_recency   = recency   <= mean_recency   * 0.5   # mua gần đây
        high_recency  = recency   >= mean_recency   * 2.0   # lâu không mua
        new_customer  = invoices  <= 1

        if high_value and high_freq and low_recency:
            return "Khách hàng Trung thành"
        if high_value and not high_freq:
            return "Khách hàng Giá trị cao"
        if high_recency and not high_value:
            return "Khách hàng Rời bỏ"
        if high_recency and high_value:
            return "Khách hàng Tiềm năng ngủ đông"
        if new_customer and low_recency:
            return "Khách hàng Mới"
        if high_freq and not high_value:
            return "Khách hàng Săn khuyến mãi"
        if low_recency and not high_freq:
            return "Khách hàng Vãng lai"
        return "Khách hàng Thông thường"

    def _cluster_description(self, profile: dict, feature_cols: list[str], global_means: dict) -> str:
        traits: list[str] = []
        for f in feature_cols:
            val  = profile.get(f, 0)
            mean = global_means.get(f, val or 1)
            if f == "TotalQuantity":
                traits.append("mua khối lượng lớn" if val >= mean * 1.25 else "mua khối lượng nhỏ")
            elif f == "TotalPrice":
                traits.append("chi tiêu cao" if val >= mean * 1.25 else "chi tiêu thấp")
            elif f == "NumInvoices":
                if val >= mean * 1.25:
                    traits.append("số hóa đơn nhiều")
            elif f == "Frequency":
                traits.append("tần suất mua cao" if val >= mean * 1.25 else "mua không thường xuyên")
            elif f == "Recency":
                traits.append("mua gần đây" if val <= mean * 0.75 else "lâu chưa mua")
        unique_traits = list(dict.fromkeys(traits[:4]))
        return "Nhóm khách hàng có đặc điểm " + ", ".join(unique_traits) + "."

    def _heuristic_strategy(
        self,
        profile: dict,
        cluster_name: str,
        holiday_ctx: list[dict],
        reference_date: datetime,
    ) -> dict:
        recency   = profile.get("Recency",    0)
        frequency = profile.get("Frequency",  0)
        price     = profile.get("TotalPrice", 0)

        # Ngắn hạn
        if recency > 120:
            short = (
                f"- Chạy win-back 14 ngày qua email/SMS cho '{cluster_name}'\n"
                "- Gửi voucher hấp dẫn kèm lý do quay lại cửa hàng\n"
                "- Retargeting quảng cáo với sản phẩm đã xem trước đây"
            )
        elif frequency >= 2:
            short = (
                f"- Tặng điểm thưởng / cashback cho '{cluster_name}'\n"
                "- Push notification sản phẩm mới phù hợp hành vi mua\n"
                "- Cross-sell combo theo lịch sử đơn hàng"
            )
        else:
            short = (
                f"- Remarketing cho '{cluster_name}' trên social và email\n"
                "- Cung cấp ưu đãi bundle hấp dẫn cho đơn đầu tiên\n"
                "- Landing page cá nhân hóa theo phân khúc"
            )
        if holiday_ctx:
            h = holiday_ctx[0]
            short += f"\n- Campaign dịp {h['name']}: offer giới hạn thời gian trước {h['date']}"

        # Dài hạn
        if price > 0:
            long = (
                f"- Xây dựng chương trình loyalty tier cho '{cluster_name}' (6-12 tháng)\n"
                "- Cá nhân hóa nội dung theo lịch sử mua hàng theo quý\n"
                "- Theo dõi CLV và tái đầu tư ngân sách ưu tiên vào đặc điểm mua\n"
                "- Phân tầng ưu đãi theo giá trị đơn hàng tích lũy cả năm"
            )
        else:
            long = (
                f"- Chuỗi nurture tự động suốt 6-12 tháng cho '{cluster_name}'\n"
                "- Tự động hóa CRM trigger toàn diện theo hành vi khách hàng\n"
                "- Tính toán lại chân dung khách để tối ưu chi phí tiếp cận dài hạn\n"
                "- Đánh giá điểm rủi ro rời bỏ để điều chỉnh ngân sách"
            )

        return {"shortterm": short, "longterm": long}

    def _is_marketing_question(self, question: str) -> bool:
        keywords = [
            "marketing", "chiến lược", "chien luoc", "khuyến mãi", "khuyen mai",
            "cụm", "cum", "khách hàng", "khach hang", "segment", "campaign",
            "upsell", "doanh thu", "giữ chân", "roi bo", "churn", "phân tích",
            "tên cụm", "cluster",
        ]
        low = question.lower()
        return any(kw in low for kw in keywords)

    def _route_skill(self, question: str) -> str:
        low = question.lower()
        if any(t in low for t in ["khuyến mãi", "khuyen mai", "ưu đãi", "dịp lễ", "tết"]):
            return "khuyến mãi theo dịp lễ"
        if any(t in low for t in ["đặt tên", "tên cụm", "cụm", "phân khúc", "segment"]):
            return "phân tích phân khúc"
        if any(t in low for t in ["ngắn hạn", "trung hạn", "dài hạn", "chiến lược"]):
            return "tối ưu chiến lược"
        return "hỏi đáp marketing"

    def _upcoming_holidays(self, reference_date: datetime) -> list[dict]:
        y = reference_date.year
        candidates = [
            {"name": "30/4 - Giải phóng miền Nam", "date": f"{y}-04-30"},
            {"name": "01/5 - Quốc tế Lao động",    "date": f"{y}-05-01"},
            {"name": "Quốc khánh 2/9",              "date": f"{y}-09-02"},
            {"name": "11.11 Sale",                  "date": f"{y}-11-11"},
            {"name": "Noel",                        "date": f"{y}-12-25"},
            {"name": "Tết Dương lịch",              "date": f"{y+1}-01-01"},
        ]
        return [
            h for h in candidates
            if datetime.strptime(h["date"], "%Y-%m-%d") >= reference_date
        ][:3]
