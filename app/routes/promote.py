from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session
import os
from passlib.context import CryptContext
from app.database import get_db
from app import models

router = APIRouter(tags=["internal"])

pwd_context = CryptContext(schemes=["sha256_crypt", "bcrypt"], deprecated="auto")
PROMOTE_TOKEN = os.getenv("PROMOTE_TOKEN")  # set this in Render env

class PromoteIn(BaseModel):
    token: str
    email: str
    password: str
    full_name: str | None = "Administrator"
    create_if_missing: bool = False

@router.post("/internal/promote-admin")
def promote_admin(payload: PromoteIn, db: Session = Depends(get_db)):
    """
    One-time promote/create admin endpoint.
    Required: set PROMOTE_TOKEN env var in Render before deploying.
    Use once, then remove this file and unset PROMOTE_TOKEN.
    """
    if not PROMOTE_TOKEN:
        raise HTTPException(status_code=503, detail="Promote endpoint not configured")

    if payload.token != PROMOTE_TOKEN:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid token")

    # Hash new password
    hashed = pwd_context.hash(payload.password)

    # Find existing user
    user = db.query(models.User).filter(models.User.email == payload.email).first()
    if user:
        user.hashed_password = hashed
        user.role = "admin"
        user.is_active = True
        db.add(user)
        db.commit()
        db.refresh(user)
        return {"status": "updated", "id": user.id, "email": user.email, "role": user.role}
    else:
        if not payload.create_if_missing:
            raise HTTPException(status_code=404, detail="User not found")
        new_user = models.User(
            email=payload.email,
            hashed_password=hashed,
            full_name=payload.full_name or "Administrator",
            role="admin",
            is_active=True
        )
        db.add(new_user)
        db.commit()
        db.refresh(new_user)
        return {"status": "created", "id": new_user.id, "email": new_user.email, "role": new_user.role}
