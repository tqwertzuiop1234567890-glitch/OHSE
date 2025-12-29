from app.database import Base

from .user import User
from .training import Training, QuizQuestion, TrainingProgress
from .incident import IncidentReport
from .module import Module  # <- added so SQLAlchemy sees the Module model

__all__ = [
    "Base",
    "User",
    "Training",
    "QuizQuestion",
    "TrainingProgress",
    "IncidentReport",
    "Module",
]
