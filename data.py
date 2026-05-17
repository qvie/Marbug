from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

import numpy as np
import pandas as pd

# ======================
# Tên cột chuẩn hoá (output)
# ======================

FEATURE_COLUMNS = [
    "TotalQuantity",
    "TotalPrice",
    "NumInvoices",
    "Frequency",
    "Recency",
]


@dataclass(slots=True)
class PreparedDataset:
    raw_df: pd.DataFrame
    clean_df: pd.DataFrame
    feature_df: pd.DataFrame
    feature_columns: list[str]
    reference_date: datetime


# ======================
# Column resolver – nhận diện cột linh hoạt từ raw CSV
# ======================

def _norm(s: str) -> str:
    """Chuẩn hoá tên cột: lowercase, bỏ khoảng trắng."""
    return "".join(s.strip().lower().split())


# Các biến thể tên cột được chấp nhận
_COLUMN_CANDIDATES: dict[str, list[str]] = {
    "Invoice":     ["Invoice", "InvoiceNo", "Invoice No", "bill_no", "invoice_id"],
    "Quantity":    ["Quantity", "Qty", "Qtty", "Units"],
    "Price":       ["Price", "UnitPrice", "Unit Price", "Amount", "PricePerUnit"],
    "InvoiceDate": ["InvoiceDate", "Invoice Date", "Date", "TxnDate", "OrderDate"],
    "Customer":    ["Customer", "CustomerID", "Customer ID", "CustID",
                    "Customer_Code", "customer_id"],
}


def resolve_columns(df_or_path: pd.DataFrame | str) -> dict[str, str]:
    """Tìm mapping tên cột chuẩn → tên cột thực tế trong dataframe/CSV.

    Args:
        df_or_path: DataFrame hoặc đường dẫn file CSV.

    Returns:
        Dict {"Invoice": "actual_col", "Quantity": "actual_col", ...}

    Raises:
        ValueError: Nếu thiếu cột bắt buộc.
    """
    if isinstance(df_or_path, str):
        actual_cols = list(pd.read_csv(df_or_path, nrows=0, encoding="utf-8").columns)
    else:
        actual_cols = list(df_or_path.columns)

    norm_actual = {_norm(c): c for c in actual_cols}
    mapping: dict[str, str] = {}

    for std, variants in _COLUMN_CANDIDATES.items():
        hit = next((norm_actual[_norm(v)] for v in variants if _norm(v) in norm_actual), None)
        if hit is None:
            raise ValueError(
                f"Thiếu cột bắt buộc cho '{std}'. "
                f"Chấp nhận: {variants}. Tìm thấy: {actual_cols}"
            )
        mapping[std] = hit

    return mapping


# ======================
# Đọc nhanh raw CSV
# ======================

def fast_read_csv(csv_path: str, resolved: dict[str, str]) -> pd.DataFrame:
    """Đọc CSV raw với chỉ các cột cần thiết, ưu tiên engine pyarrow."""
    usecols = [resolved["Invoice"], resolved["Quantity"],
               resolved["Price"], resolved["InvoiceDate"], resolved["Customer"]]
    dtypes = {
        resolved["Invoice"]:  "string",
        resolved["Quantity"]: "float64",
        resolved["Price"]:    "float64",
        resolved["Customer"]: "string",
    }
    kwargs: dict = dict(
        usecols=usecols,
        dtype=dtypes,
        parse_dates=[resolved["InvoiceDate"]],
        encoding="utf-8",
        memory_map=True,
        low_memory=False,
    )
    try:
        return pd.read_csv(csv_path, engine="pyarrow", **kwargs)
    except Exception:
        return pd.read_csv(csv_path, **kwargs)


# ======================
# Làm sạch & tính feature
# ======================

def prepare_customer_features(
    df_raw: pd.DataFrame,
    resolved: dict[str, str],
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Làm sạch dữ liệu raw và tính feature theo từng khách hàng.

    Pipeline:
        1. Drop null trên 5 cột bắt buộc
        2. Ép kiểu số; lọc Quantity > 0 và Price > 0
        3. Parse ngày, drop ngày lỗi
        4. GroupBy CustomerID → tổng hợp feature
        5. Tính Recency (ngày kể từ lần mua cuối)
        6. Tính Frequency (hóa đơn / tháng hoạt động)

    Returns:
        (agg_df, df_clean)
            agg_df   – DataFrame cấp khách hàng với các feature chuẩn
            df_clean – DataFrame giao dịch đã làm sạch
    """
    invoice_col  = resolved["Invoice"]
    qty_col      = resolved["Quantity"]
    price_col    = resolved["Price"]
    date_col     = resolved["InvoiceDate"]
    customer_col = resolved["Customer"]

    # 1. Drop null
    df = df_raw.dropna(subset=[invoice_col, qty_col, price_col, date_col, customer_col]).copy()

    # 2. Ép kiểu số & lọc hợp lệ
    df[qty_col]   = pd.to_numeric(df[qty_col],   errors="coerce")
    df[price_col] = pd.to_numeric(df[price_col], errors="coerce")
    df = df[(df[qty_col] > 0) & (df[price_col] > 0)]

    # Ép kiểu string cho Customer và Invoice (tối ưu memory)
    if df[customer_col].dtype.name not in ("string", "object", "category"):
        df[customer_col] = df[customer_col].astype("string")
    if df[invoice_col].dtype.name not in ("string", "object", "category"):
        df[invoice_col] = df[invoice_col].astype("string")
    df[customer_col] = df[customer_col].astype("category")
    df[invoice_col]  = df[invoice_col].astype("category")

    # 3. Parse ngày & drop lỗi
    df[date_col] = pd.to_datetime(df[date_col], errors="coerce", dayfirst=True)
    df = df.dropna(subset=[date_col])

    # Tổng tiền mỗi dòng
    df["_LineTotal"] = df[qty_col] * df[price_col]

    # Ngày tham chiếu = ngày giao dịch max trong tập dữ liệu
    overall_max = pd.to_datetime(df[date_col].max(), errors="coerce")

    # 4. Tổng hợp theo Customer
    g = df.groupby(customer_col, observed=True)

    agg = pd.DataFrame({
        "TotalQuantity": g[qty_col].sum(),
        "TotalPrice":    g["_LineTotal"].sum(),
        "NumInvoices":   g[invoice_col].nunique(),
        "FirstInvoice":  g[date_col].min(),
        "LastInvoice":   g[date_col].max(),
    }).reset_index().rename(columns={customer_col: "CustomerID"})

    agg["FirstInvoice"] = pd.to_datetime(agg["FirstInvoice"], errors="coerce")
    agg["LastInvoice"]  = pd.to_datetime(agg["LastInvoice"],  errors="coerce")

    # 5. Recency (ngày)
    agg["Recency"] = (overall_max - agg["LastInvoice"]).dt.days.astype("int32")

    # 6. Frequency (hóa đơn / tháng)
    active_days = (agg["LastInvoice"] - agg["FirstInvoice"]).dt.days.astype("int32")
    active_days = active_days.mask(active_days <= 0, 1)
    active_months = (active_days / 30.0).mask(lambda s: s < (1 / 30), 1 / 30)
    agg["Frequency"] = (agg["NumInvoices"] / active_months).astype("float32")

    # Ép kiểu cuối
    agg["TotalQuantity"] = agg["TotalQuantity"].astype("float32")
    agg["TotalPrice"]    = agg["TotalPrice"].astype("float64")
    agg["NumInvoices"]   = agg["NumInvoices"].astype("int32")

    return agg, df


# ======================
# DataProcessor – API chính cho main.py / db.py
# ======================

class DataProcessor:
    """Xử lý raw CSV → PreparedDataset sẵn sàng cho model."""

    def __init__(self, reference_date: datetime | None = None) -> None:
        self.reference_date = reference_date or datetime.now()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def prepare_from_csv(
        self,
        csv_path: str,
        feature_columns: list[str] | None = None,
    ) -> PreparedDataset:
        """Đọc raw CSV, làm sạch, tính feature.

        Args:
            csv_path: Đường dẫn file CSV gốc.
            feature_columns: Danh sách cột feature muốn dùng.
                             Mặc định dùng FEATURE_COLUMNS.

        Returns:
            PreparedDataset
        """
        resolved = resolve_columns(csv_path)
        df_raw   = fast_read_csv(csv_path, resolved)
        return self._build_dataset(df_raw, resolved, feature_columns)

    def prepare_from_dataframe(
        self,
        dataframe: pd.DataFrame,
        feature_columns: list[str] | None = None,
    ) -> PreparedDataset:
        """Nhận DataFrame raw (chưa aggregate), làm sạch, tính feature.

        Dùng khi dữ liệu đã được load sẵn vào memory.
        """
        resolved = resolve_columns(dataframe)
        return self._build_dataset(dataframe, resolved, feature_columns)

    def prepare_from_aggregated(
        self,
        dataframe: pd.DataFrame,
        feature_columns: list[str] | None = None,
    ) -> PreparedDataset:
        """Nhận DataFrame đã aggregate sẵn (có CustomerID, TotalQuantity…).

        Dùng khi main.py đã gọi prepare_customer_features() trước đó.
        """
        self._validate_aggregated(dataframe)
        clean_df = dataframe.copy()
        selected = self._select_features(clean_df, feature_columns)
        feature_df = clean_df[selected].astype(float)

        return PreparedDataset(
            raw_df=dataframe,
            clean_df=clean_df,
            feature_df=feature_df,
            feature_columns=selected,
            reference_date=self.reference_date,
        )

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _build_dataset(
        self,
        df_raw: pd.DataFrame,
        resolved: dict[str, str],
        feature_columns: list[str] | None,
    ) -> PreparedDataset:
        agg_df, df_clean = prepare_customer_features(df_raw, resolved)
        selected   = self._select_features(agg_df, feature_columns)
        feature_df = agg_df[selected].astype(float)

        return PreparedDataset(
            raw_df=df_raw,
            clean_df=agg_df,
            feature_df=feature_df,
            feature_columns=selected,
            reference_date=self.reference_date,
        )

    def _validate_aggregated(self, dataframe: pd.DataFrame) -> None:
        """Kiểm tra DataFrame đã aggregate có đủ cột tối thiểu."""
        required = ["CustomerID"] + FEATURE_COLUMNS
        missing = [c for c in required if c not in dataframe.columns]
        if missing:
            raise ValueError(
                f"DataFrame thiếu cột: {missing}. "
                f"Cần có: {required}"
            )

    def _select_features(
        self,
        dataframe: pd.DataFrame,
        feature_columns: list[str] | None,
    ) -> list[str]:
        if feature_columns:
            bad = [c for c in feature_columns if c not in dataframe.columns]
            if bad:
                raise ValueError(f"Không tìm thấy cột feature: {bad}")
            if "CustomerID" in feature_columns:
                raise ValueError("CustomerID là khoá chính, không đưa vào feature.")
            return feature_columns

        return [c for c in FEATURE_COLUMNS if c in dataframe.columns]
