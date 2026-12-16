from functools import cache
from math import isfinite
from threading import Lock
from typing import TYPE_CHECKING

from app.core.config import settings

if TYPE_CHECKING:
    from sentence_transformers import CrossEncoder

_inference_lock = Lock()


@cache
def load_reranker(*, local_files_only: bool = True) -> "CrossEncoder":
    from sentence_transformers import CrossEncoder

    return CrossEncoder(
        settings.reranker_model_name,
        revision=settings.reranker_model_revision,
        cache_folder=str(settings.embedding_cache_dir),
        device=settings.embedding_device,
        max_length=512,
        local_files_only=local_files_only,
        model_kwargs={"use_safetensors": True},
    )


def score_passages(query: str, passages: list[str]) -> list[float]:
    # Share one model per API process and bound concurrent inference on its device.
    with _inference_lock:
        scores = (
            load_reranker()
            .predict(
                [(query, passage) for passage in passages],
                batch_size=settings.reranker_batch_size,
                show_progress_bar=False,
            )
            .tolist()
        )
    if len(scores) != len(passages) or any(not isfinite(score) for score in scores):
        raise ValueError("The cross-encoder returned invalid scores.")
    return scores
