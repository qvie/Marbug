from __future__ import annotations
# -*- coding: utf-8 -*-

"""
FastAPI server - Cầu nối giữa Python backend và Next.js frontend.

Chạy:
    uvicorn server:app --host 0.0.0.0 --port 8000 --reload
Hoặc:
    python server.py
"""

import json
import os
import shutil
import tempfile
from pathlib import Path
from typing import Any

import uvicorn
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse
import pandas as pd
from pydantic import BaseModel

from AI import MarketingAIService
from chatbot import MarketingChatbot
from data import DataProcessor
from db import DatabaseManager
from model import IncrementalKMeansSegmenter
from main import run_pipeline, run_chat

app = FastAPI(
    title="Markbug API",
    description="API kết nối Python backend (phân cụm + chatbot) với Next.js frontend",
    version="1.0.0",
)

# Cho phép Next.js (localhost:3000) gọi vào
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

EXPORT_ROOT = Path("exports")


# ─────────────────────────────────────────────
# 1. PIPELINE: Upload file CSV → Phân cụm
# ─────────────────────────────────────────────
@app.post("/api/pipeline")
async def pipeline(
    file: UploadFile = File(...),
    k: int = Form(0),
):
    """
    Nhận file CSV và số cụm K từ frontend.
    Chạy toàn bộ pipeline phân cụm, lưu kết quả vào exports/.
    """
    if not file.filename or not file.filename.endswith(".csv"):
        raise HTTPException(status_code=400, detail="Chỉ hỗ trợ file CSV.")

    # Lưu file tạm thời
    tmp_dir = Path(tempfile.mkdtemp())
    tmp_path = tmp_dir / file.filename
    try:
        content = await file.read()
        tmp_path.write_bytes(content)

        result = run_pipeline(
            file_path=str(tmp_path),
            k=k,
            feature_columns=None,
            export_root=str(EXPORT_ROOT),
        )
        return JSONResponse(content=result)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


# ─────────────────────────────────────────────
# 2. RESULTS: Trả về kết quả phân cụm mới nhất
# ─────────────────────────────────────────────
def _read_csv_as_records(csv_path: Path) -> list[dict]:
    """Đọc CSV với encoding robust và strip khoảng trắng."""
    if not csv_path.exists():
        return []
    import csv
    rows = []
    # Dùng utf-8-sig để xử lý BOM nếu có
    with open(csv_path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            # Strip khoảng trắng cho cả key và value
            clean_row = {str(k).strip(): str(v).strip() for k, v in row.items()}
            rows.append(clean_row)
    return rows


@app.get("/api/results")
def results():
    """
    Trả về dữ liệu cụm phân mới nhất từ exports/:
    - data      : model.csv  (danh sách khách hàng)
    - clusters  : details.csv (thông tin cụm)
    - strategies: strategy.csv (chiến lược)
    """
    batch_dirs = sorted(
        [d for d in EXPORT_ROOT.iterdir() if d.is_dir() and d.name.isdigit()],
        key=lambda d: int(d.name),
        reverse=True,
    )
    if not batch_dirs:
        return JSONResponse(content={"data": [], "clusters": [], "strategies": []})

    latest = batch_dirs[0]
    model_rows     = _read_csv_as_records(latest / "model.csv")
    details_rows   = _read_csv_as_records(latest / "details.csv")
    strategy_rows  = _read_csv_as_records(latest / "strategy.csv")

    # Build name/strategy maps from details & strategy
    name_map: dict[str, str] = {}
    for d in details_rows:
        cid = str(d.get("clusterId", "")).strip()
        if cid != "":
            name_map[cid] = d.get("clusterName", f"Cụm {cid}")

    strategy_map: dict[str, dict] = {}
    for s in strategy_rows:
        cid = str(s.get("clusterId", "")).strip()
        if cid != "":
            strategy_map[cid] = {
                "shortterm": s.get("shortterm", ""),
                "longterm":  s.get("longterm",  ""),
            }

    # Enrich model rows
    data_out = []
    for i, row in enumerate(model_rows):
        cid = str(row.get("clusterId", "")).strip()
        strat = strategy_map.get(cid, {})
        data_out.append({
            "id":            i,
            "customerId":    row.get("CustomerID", ""),
            "totalQuantity": float(row.get("TotalQuantity") or 0),
            "totalPrice":    float(row.get("TotalPrice") or 0),
            "numInvoices":   int(float(row.get("NumInvoices") or 0)),
            "frequency":     float(row.get("Frequency") or 0),
            "recency":       float(row.get("Recency") or 0),
            "clusterName":   name_map.get(cid, f"Cụm {cid}"),
            "strategy":      f"Ngắn hạn: {strat.get('shortterm','')} | Dài hạn: {strat.get('longterm','')}",
        })

    clusters_out = [
        {
            "id":          d.get("clusterId", ""),
            "name":        d.get("clusterName", ""),
            "description": d.get("clusterDescription", ""),
        }
        for d in details_rows
    ]

    strategies_out = [
        {
            "id":        s.get("clusterId", ""),
            "name":      name_map.get(s.get("clusterId",""), s.get("clusterName", "")),
            "shortterm": s.get("shortterm", ""),
            "longterm":  s.get("longterm",  ""),
        }
        for s in strategy_rows
    ]

    return JSONResponse(content={
        "data":       data_out,
        "clusters":   clusters_out,
        "strategies": strategies_out,
    })


# ─────────────────────────────────────────────
# 3. CHATBOT: Hỏi đáp marketing AI
# ─────────────────────────────────────────────
class ChatRequest(BaseModel):
    question: str
    session_id: str | None = None
    cluster_count: int | None = None


class StrategyUpdate(BaseModel):
    clusterId: str
    shortterm: str
    longterm: str


@app.post("/api/strategy/update")
def update_strategy(req: StrategyUpdate):
    db_manager = DatabaseManager(export_root=str(EXPORT_ROOT))
    ai_service = MarketingAIService()
    try:
        db_manager.update_strategy(req.clusterId, req.shortterm, req.longterm)
        
        # Lấy clusterName từ CSV hiện tại để tạo văn bản embed
        batch_dirs = sorted(
            [d for d in EXPORT_ROOT.iterdir() if d.is_dir() and d.name.isdigit()],
            key=lambda d: int(d.name),
            reverse=True,
        )
        if batch_dirs:
            strategy_csv = batch_dirs[0] / "strategy.csv"
            if strategy_csv.exists():
                df = pd.read_csv(strategy_csv)
                cluster_name = ""
                matched = df[df['clusterId'].astype(str) == str(req.clusterId)]
                if not matched.empty:
                    cluster_name = matched.iloc[0].get('clusterName', '')
                
                content = (
                    f"Cụm {req.clusterId} - {cluster_name}: "
                    f"Ngắn hạn: {req.shortterm}. Dài hạn: {req.longterm}."
                )
                new_vector = ai_service._embedding_backend().embed_query(content)
                db_manager.update_strategy_embedding(req.clusterId, content, new_vector)
                
        return {"status": "success"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/export")
def export_excel():
    batch_dirs = sorted(
        [d for d in EXPORT_ROOT.iterdir() if d.is_dir() and d.name.isdigit()],
        key=lambda d: int(d.name),
        reverse=True,
    )
    if not batch_dirs:
        raise HTTPException(status_code=404, detail="Không có dữ liệu")
    latest = batch_dirs[0]
    
    model_csv = latest / "model.csv"
    details_csv = latest / "details.csv"
    strategy_csv = latest / "strategy.csv"
    
    tmp_path = Path(tempfile.mkdtemp()) / "export.xlsx"
    try:
        with pd.ExcelWriter(tmp_path, engine="openpyxl") as writer:
            if model_csv.exists(): pd.read_csv(model_csv).to_excel(writer, sheet_name="KhachHang", index=False)
            if details_csv.exists(): pd.read_csv(details_csv).to_excel(writer, sheet_name="Cum", index=False)
            if strategy_csv.exists(): pd.read_csv(strategy_csv).to_excel(writer, sheet_name="ChienLuoc", index=False)
        return FileResponse(tmp_path, filename="export.xlsx")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/export/csv")
def export_csv():
    """Xuất trực tiếp file chiến lược chứa các chỉnh sửa của người dùng"""
    batch_dirs = sorted(
        [d for d in EXPORT_ROOT.iterdir() if d.is_dir() and d.name.isdigit()],
        key=lambda d: int(d.name),
        reverse=True,
    )
    if not batch_dirs:
        raise HTTPException(status_code=404, detail="Không có dữ liệu")
    latest = batch_dirs[0]
    strategy_csv = latest / "strategy.csv"
    if not strategy_csv.exists():
        raise HTTPException(status_code=404, detail="Chưa có file chiến lược")
    return FileResponse(strategy_csv, filename="chien_luoc.csv", media_type="text/csv")


@app.post("/api/chat")
def chat(req: ChatRequest):
    """
    Nhận câu hỏi và trả về câu trả lời từ MarketingChatbot.
    Duy trì session_id để chatbot nhớ lịch sử hội thoại.
    """
    if not req.question.strip():
        raise HTTPException(status_code=400, detail="Câu hỏi không được trống.")
    try:
        result = run_chat(
            question=req.question,
            cluster_count=req.cluster_count,
            session_id=req.session_id,
        )
        return JSONResponse(content=result)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ─────────────────────────────────────────────
# 4. HEALTH CHECK
# ─────────────────────────────────────────────
@app.get("/api/health")
def health():
    return {"status": "ok", "service": "Markbug API"}


if __name__ == "__main__":
    uvicorn.run("endpoint:app", host="0.0.0.0", port=8000, reload=True)
