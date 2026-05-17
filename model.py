from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import joblib
import numpy as np
import pandas as pd
from sklearn.cluster import MiniBatchKMeans
from sklearn.metrics import calinski_harabasz_score, davies_bouldin_score, silhouette_score
from sklearn.preprocessing import StandardScaler


MODEL_FILENAME  = "segmenter.joblib"


@dataclass(slots=True)
class ClusterResult:
    cluster_count:   int
    labels:          np.ndarray
    metrics:         dict[str, float]
    feature_columns: list[str]
    working_df:      pd.DataFrame
    mode:            str   # "init" | "incremental"


class IncrementalKMeansSegmenter:
    """MiniBatchKMeans với khả năng lưu/load và incremental update.

    Luồng:
        - Lần đầu: fit toàn bộ dữ liệu → lưu model
        - Lần sau: load model cũ → partial_fit dữ liệu mới (incremental)
    """

    def __init__(self, batch_size: int = 256, random_state: int = 42) -> None:
        self.batch_size   = batch_size
        self.random_state = random_state
        self.scaler:    StandardScaler  | None = None
        self.estimator: MiniBatchKMeans | None = None
        self._model_dir: Path | None = None

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def fit_predict(
        self,
        clean_df:            pd.DataFrame,
        feature_df:          pd.DataFrame,
        requested_k:         int,
        historical_profiles: pd.DataFrame | None = None,
        model_dir:           str | None = None,
    ) -> ClusterResult:
        """Fit (init hoặc incremental) và trả về ClusterResult.

        Args:
            clean_df:            DataFrame đã làm sạch (có CustomerID).
            feature_df:          DataFrame chỉ chứa cột feature (số).
            requested_k:         Số cụm mong muốn (0 = tự tìm tối ưu).
            historical_profiles: Profile cụm cũ để học cùng.
            model_dir:           Thư mục lưu file model (.joblib).
        """
        if requested_k != 0 and requested_k < 2:
            raise ValueError("k phải bằng 0 (tự chọn) hoặc >= 2.")
        if len(feature_df) < 3:
            raise ValueError("Cần ít nhất 3 dòng dữ liệu.")

        self._model_dir = Path(model_dir) if model_dir else None
        saved_path      = self._model_path()

        if saved_path and saved_path.exists():
            self._load(saved_path)
            # Khôi phục nếu user bắt buộc một K khác với K đã lưu
            if requested_k != 0 and requested_k != self.estimator.n_clusters:
                print(f"⚠️ K yêu cầu ({requested_k}) khác model cũ ({self.estimator.n_clusters}). Bắt buộc chạy lại từ đầu!")
                run_incremental = False
            else:
                run_incremental = True
        else:
            run_incremental = False

        if run_incremental:
            # ===================== INCREMENTAL UPDATE =====================
            mode   = "incremental"
            matrix = self.scaler.transform(feature_df)   # dùng scaler cũ
            print(f"🔄 Incremental update: load model từ {saved_path}")
            print(f"   Cluster count giữ nguyên: K={self.estimator.n_clusters}")
            for chunk in self._iter_chunks(matrix):
                self.estimator.partial_fit(chunk)
            cluster_count = self.estimator.n_clusters
        else:
            # ===================== INIT (train từ đầu) ====================
            mode    = "init"
            hist    = (historical_profiles if historical_profiles is not None
                       else pd.DataFrame(columns=feature_df.columns))
            hist_mx = hist.reindex(columns=feature_df.columns).astype(float, errors="ignore")

            # Fit scaler trên cả data cũ lẫn mới
            scaler_src = pd.concat([feature_df, hist_mx], ignore_index=True) if not hist_mx.empty else feature_df
            self.scaler = StandardScaler()
            self.scaler.fit(scaler_src)

            matrix     = self.scaler.transform(feature_df)
            hist_scaled = self.scaler.transform(hist_mx) if not hist_mx.empty else np.empty((0, matrix.shape[1]))

            cluster_count = self._resolve_k(matrix, requested_k)
            print(f"🚀 Init train: K={cluster_count}")

            self.estimator = MiniBatchKMeans(
                n_clusters=cluster_count,
                init="k-means++",
                n_init=10,
                batch_size=min(self.batch_size, len(feature_df)),
                random_state=self.random_state,
            )
            fit_source = np.vstack([hist_scaled, matrix]) if len(hist_scaled) else matrix
            self.estimator.fit(fit_source)

            # Thêm incremental pass để ổn định
            for chunk in self._iter_chunks(matrix):
                self.estimator.partial_fit(chunk)

        labels  = self.estimator.predict(matrix)
        metrics = self._measure(matrix, labels)
        self._print_metrics(metrics, cluster_count)

        # Lưu model sau mỗi lần chạy
        if saved_path:
            self._save(saved_path)
            print(f"💾 Model đã lưu: {saved_path}")

        working_df = clean_df.copy()
        working_df["clusterId"] = labels

        return ClusterResult(
            cluster_count=cluster_count,
            labels=labels,
            metrics=metrics,
            feature_columns=list(feature_df.columns),
            working_df=working_df,
            mode=mode,
        )

    # ------------------------------------------------------------------
    # Save / Load
    # ------------------------------------------------------------------

    def save(self, path: str | Path) -> None:
        self._save(Path(path))

    def load(self, path: str | Path) -> None:
        self._load(Path(path))

    def _model_path(self) -> Path | None:
        if self._model_dir is None:
            return None
        self._model_dir.mkdir(parents=True, exist_ok=True)
        return self._model_dir / MODEL_FILENAME

    def _save(self, path: Path) -> None:
        state = {"scaler": self.scaler, "estimator": self.estimator}
        joblib.dump(state, path)

    def _load(self, path: Path) -> None:
        state = joblib.load(path)
        self.scaler    = state["scaler"]
        self.estimator = state["estimator"]

    # ------------------------------------------------------------------
    # K resolution
    # ------------------------------------------------------------------

    def _resolve_k(self, matrix: np.ndarray, requested_k: int) -> int:
        if requested_k != 0:
            return requested_k

        upper = min(10, len(matrix) - 1)
        print(f"🔍 Tìm K tối ưu trong khoảng [2, {upper}]...")
        candidates = []
        for k in range(2, upper + 1):
            est = MiniBatchKMeans(
                n_clusters=k,
                init="k-means++",
                n_init=10,
                batch_size=min(self.batch_size, len(matrix)),
                random_state=self.random_state,
            )
            lbs  = est.fit_predict(matrix)
            mets = self._measure(matrix, lbs)
            score = (
                mets["silhouette"]                            * 0.5
                + np.tanh(mets["calinski_harabasz"] / 1000.) * 0.3
                + (1. / (1. + mets["davies_bouldin"]))        * 0.2
            )
            print(f"   K={k}: Sil={mets['silhouette']:.4f}  "
                  f"CH={mets['calinski_harabasz']:.1f}  "
                  f"DB={mets['davies_bouldin']:.4f}  Score={score:.4f}")
            candidates.append((score, k))

        candidates.sort(reverse=True)
        best_k = candidates[0][1]
        print(f"✅ K tối ưu: {best_k}")
        return best_k

    # ------------------------------------------------------------------
    # Metrics
    # ------------------------------------------------------------------

    def _measure(self, matrix: np.ndarray, labels: np.ndarray) -> dict[str, float]:
        if len(set(labels)) < 2:
            return {"silhouette": 0.0, "calinski_harabasz": 0.0, "davies_bouldin": 0.0}
        # Subsample nếu dữ liệu quá lớn để tính silhouette nhanh hơn
        if len(matrix) > 10_000:
            idx = np.random.choice(len(matrix), 10_000, replace=False)
            m_s, l_s = matrix[idx], labels[idx]
        else:
            m_s, l_s = matrix, labels
        return {
            "silhouette":         float(silhouette_score(m_s, l_s)),
            "calinski_harabasz":  float(calinski_harabasz_score(matrix, labels)),
            "davies_bouldin":     float(davies_bouldin_score(matrix, labels)),
        }

    def _print_metrics(self, metrics: dict[str, float], k: int) -> None:
        print(f"\n📊 Chỉ số đánh giá clustering (K={k}):")
        print(f"   Silhouette Score      : {metrics['silhouette']:.4f}  "
              f"(càng gần 1 càng tốt, > 0.5 là tốt)")
        print(f"   Calinski-Harabasz     : {metrics['calinski_harabasz']:.2f}  "
              f"(càng lớn càng tốt)")
        print(f"   Davies-Bouldin Index  : {metrics['davies_bouldin']:.4f}  "
              f"(càng nhỏ càng tốt, < 1.0 là tốt)\n")

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _iter_chunks(self, matrix: np.ndarray) -> Iterable[np.ndarray]:
        step = max(1, min(self.batch_size, len(matrix)))
        for start in range(0, len(matrix), step):
            yield matrix[start:start + step]
