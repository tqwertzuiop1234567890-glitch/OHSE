from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime

class QuizQuestionBase(BaseModel):
    question: str
    option_a: str
    option_b: str
    option_c: str
    option_d: str
    correct_answer: str
    points: int = 1

class QuizQuestionCreate(QuizQuestionBase):
    training_id: int

class QuizQuestion(QuizQuestionBase):
    id: int
    training_id: int

    class Config:
        orm_mode = True

class TrainingBase(BaseModel):
    title: str
    description: Optional[str] = None
    content: str
    duration_minutes: int = 30
    is_active: bool = True

class TrainingCreate(TrainingBase):
    pass

class TrainingUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    content: Optional[str] = None
    duration_minutes: Optional[int] = None
    is_active: Optional[bool] = None

class Training(TrainingBase):
    id: int
    created_by: int
    created_at: datetime
    updated_at: Optional[datetime] = None
    questions: List[QuizQuestion] = []

    class Config:
        orm_mode = True

class TrainingProgressBase(BaseModel):
    user_id: int
    training_id: int

class TrainingProgressCreate(TrainingProgressBase):
    pass

class TrainingProgressUpdate(BaseModel):
    completed: Optional[bool] = None
    score: Optional[float] = None

class TrainingProgress(TrainingProgressBase):
    id: int
    completed: bool
    score: float
    completed_at: Optional[datetime] = None
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        orm_mode = True

class QuizAnswer(BaseModel):
    question_id: int
    answer: str

class QuizSubmission(BaseModel):
    training_id: int
    answers: List[QuizAnswer]
