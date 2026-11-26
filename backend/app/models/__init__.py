"""JanSahayak AI SQLAlchemy model package."""
from backend.app.models.base import Base, CommonModel
from backend.app.models.registry import ALL_MODELS

__all__ = ["Base", "CommonModel", "ALL_MODELS"]
