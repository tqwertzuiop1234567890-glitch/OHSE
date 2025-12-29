from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from datetime import timedelta
from app.database import get_db
from app import models, schemas
from app.auth import (
    get_password_hash, verify_password, create_access_token,
    get_current_active_user, ACCESS_TOKEN_EXPIRE_MINUTES, pwd_context
)

router = APIRouter(tags=["auth"])

@router.post("/register", response_model=schemas.User)
def register(user: schemas.UserCreate, db: Session = Depends(get_db)):
    db_user = db.query(models.User).filter(models.User.email == user.email).first()
    if db_user:
        raise HTTPException(status_code=400, detail="Email already registered")
    hashed = get_password_hash(user.password)
    new_user = models.User(
        email=user.email,
        hashed_password=hashed,
        full_name=user.full_name,
        department=user.department,
        position=user.position
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return new_user

@router.post("/login", response_model=schemas.Token)
def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = db.query(models.User).filter(models.User.email == form_data.username).first()
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Incorrect email or password")
    if not user.is_active:
        raise HTTPException(status_code=400, detail="Inactive user")

    # If the stored hash uses an older scheme (e.g., bcrypt) and we prefer sha256_crypt,
    # re-hash the password with the preferred scheme and update the DB.
    try:
        if pwd_context.needs_update(user.hashed_password):
            user.hashed_password = get_password_hash(form_data.password)
            db.add(user)
            db.commit()
            db.refresh(user)
    except Exception:
        # don't break login if rehash fails for some reason; log in anyway
        pass

    access_token = create_access_token(data={"sub": user.email})
    return {"access_token": access_token, "token_type": "bearer"}

@router.get("/me", response_model=schemas.User)
def me(current_user: models.User = Depends(get_current_active_user)):
    return current_user

@router.post("/refresh", response_model=schemas.Token)
def refresh(current_user: models.User = Depends(get_current_active_user)):
    access_token = create_access_token(data={"sub": current_user.email})
    return {"access_token": access_token, "token_type": "bearer"}
