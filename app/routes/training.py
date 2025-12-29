from typing import List
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.database import get_db
from app import models, schemas
from app.auth import get_current_active_user

router = APIRouter(tags=["training"])


@router.get("/", response_model=List[schemas.Training])
def list_trainings(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user),
):
    """
    Return active trainings. Accessible to any authenticated active user.
    """
    trainings = (
        db.query(models.Training)
        .filter(models.Training.is_active == True)
        .offset(skip)
        .limit(limit)
        .all()
    )
    return trainings


@router.get("/progress")
def get_my_progress(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user),
):
    """
    Return the current user's training progress, with training info included.
    """
    rows = (
        db.query(models.TrainingProgress)
        .filter(models.TrainingProgress.user_id == current_user.id)
        .all()
    )

    result = []
    for r in rows:
        tr_obj = db.query(models.Training).filter(models.Training.id == r.training_id).first()
        tr = None
        if tr_obj:
            tr = {"id": tr_obj.id, "title": tr_obj.title, "description": tr_obj.description}

        result.append(
            {
                "id": r.id,
                "training": tr,
                "completed": bool(r.completed),
                "score": float(r.score or 0.0),
                "completed_at": r.completed_at,
                "created_at": r.created_at,
                "updated_at": r.updated_at,
            }
        )

    return result


@router.get("/{training_id}", response_model=schemas.Training)
def get_training(
    training_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user),
):
    """
    Return a single training (including quiz questions).
    """
    training = (
        db.query(models.Training)
        .filter(models.Training.id == training_id, models.Training.is_active == True)
        .first()
    )
    if not training:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Training not found")
    return training


@router.post("/{training_id}/submit-quiz")
def submit_quiz(
    training_id: int,
    submission: schemas.QuizSubmission,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user),
):
    """
    Accept quiz answers, compute score, save or update TrainingProgress for the user.
    Returns { score, completed, completed_at }.
    """
    training = (
        db.query(models.Training)
        .filter(models.Training.id == training_id, models.Training.is_active == True)
        .first()
    )
    if not training:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Training not found")

    # Build question map
    questions = {q.id: q for q in training.questions}

    earned = 0
    total_points = 0
    for ans in submission.answers:
        q = questions.get(ans.question_id)
        if not q:
            continue
        pts = q.points or 1
        total_points += pts
        if ans.answer and ans.answer.strip().lower() == (q.correct_answer or "").strip().lower():
            earned += pts

    score_percent = (earned / total_points * 100) if total_points > 0 else 0.0
    completed = True if score_percent >= 50.0 else False

    prog = (
        db.query(models.TrainingProgress)
        .filter(
            models.TrainingProgress.user_id == current_user.id,
            models.TrainingProgress.training_id == training_id,
        )
        .first()
    )

    now = datetime.utcnow()
    if not prog:
        prog = models.TrainingProgress(
            user_id=current_user.id,
            training_id=training_id,
            completed=completed,
            score=score_percent,
            completed_at=now if completed else None,
            created_at=now,
        )
        db.add(prog)
    else:
        prog.score = score_percent
        prog.completed = completed
        prog.completed_at = now if completed else prog.completed_at
        prog.updated_at = now
        db.add(prog)

    db.commit()
    db.refresh(prog)

    return {"score": round(score_percent, 2), "completed": completed, "completed_at": prog.completed_at}
