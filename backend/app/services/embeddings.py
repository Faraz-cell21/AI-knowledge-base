from functools import cache
from math import hypot, isclose
from typing import TYPE_CHECKING

from app.core.config import settings

if TYPE_CHECKING:
    from sentence_transformers import SentenceTransformer

# Stored with each vector so chunks embedded by a different model can be detected.
EMBEDDING_MODEL = f"{settings.embedding_model_name}@{settings.embedding_model_revision}"
EMBEDDING_DIMENSION = settings.embedding_dimension


@cache
def load_embedding_model() -> "SentenceTransformer":
    # Load only in the process that performs inference, after Celery forks.
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(
        settings.embedding_model_name,
        revision=settings.embedding_model_revision,
        cache_folder=str(settings.embedding_cache_dir),
        device=settings.embedding_device,
        model_kwargs={"use_safetensors": True},
    )


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Encode passages as unit-length vectors in input order."""
    if not texts:
        return []

    encoded = load_embedding_model().encode(
        texts,
        batch_size=settings.embedding_batch_size,
        normalize_embeddings=True,
        convert_to_numpy=True,
        show_progress_bar=False,
    )
    vectors = encoded.tolist()
    if len(vectors) != len(texts) or any(
        len(vector) != EMBEDDING_DIMENSION or not isclose(hypot(*vector), 1.0, abs_tol=1e-5)
        for vector in vectors
    ):
        raise ValueError("The embedding model returned invalid vectors.")
    return vectors
