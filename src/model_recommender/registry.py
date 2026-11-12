"""Public registry API; implementation is shared with the validated dataset loader."""

from model_recommender.datasets import DEFAULT_REGISTRY, DatasetSpec, read_registry

__all__ = ["DEFAULT_REGISTRY", "DatasetSpec", "read_registry"]
