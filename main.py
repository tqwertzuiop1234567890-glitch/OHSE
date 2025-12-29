from fastapi import FastAPI, Depends, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import JSONResponse
from app.database import engine, SessionLocal
from app import models
from app.routes import auth, users, training, incidents, uploads
from app.routes import modules as modules_router
import os
from dotenv import load_dotenv

# auth helper (for hashing)
from app.auth import get_password_hash

# Load env early so we can read admin creds and CORS
load_dotenv()

# Ensure static directories exist (for Render and other deployments)
STATIC_ROOT = "app/static"
os.makedirs(STATIC_ROOT, exist_ok=True)
os.makedirs(os.path.join(STATIC_ROOT, "uploads"), exist_ok=True)
os.makedirs(os.path.join(STATIC_ROOT, "certificates"), exist_ok=True)

# Ensure modules dir exists if using defaults
MODULES_DIR = os.getenv("MODULES_DIR", "app/static/modules")
os.makedirs(MODULES_DIR, exist_ok=True)

models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="OHSE Training & Incident Reporting", version="1.0.0")

# Parse CORS_ORIGINS safely. If empty, default to allow all origins (useful for quick testing).
cors_raw = os.getenv("CORS_ORIGINS", "").strip()
if cors_raw:
    origins = [o.strip() for o in cors_raw.split(",") if o.strip()]
else:
    # WARNING: allowing all origins is insecure in production. Set CORS_ORIGINS env var to restrict origins.
    print("WARNING: CORS_ORIGINS is empty — allowing all origins for development. Set CORS_ORIGINS in production.")
    origins = ["*"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static files directory
app.mount("/static", StaticFiles(directory=STATIC_ROOT), name="static")

# Include routers
app.include_router(auth.router, prefix="/api/auth", tags=["auth"])
app.include_router(users.router, prefix="/api/users", tags=["users"])
app.include_router(training.router, prefix="/api/training", tags=["training"])
app.include_router(incidents.router, prefix="/api/incidents", tags=["incidents"])
app.include_router(uploads.router, prefix="/api/uploads", tags=["uploads"])
# Register modules router (new)
app.include_router(modules_router.router, prefix="/api/modules", tags=["modules"])
from app.routes.ai_assistant import router as ai_router
app.include_router(ai_router)
"""try:
    # Import and register temporary promote-admin router (one-time use)
    from app.routes.promote import router as promote_router
    app.include_router(promote_router)
    print("Mounted promote_admin router")
except Exception as _err:
    # Log but do not prevent the app from starting if there's an import error
    print("promote router import failed:", _err)"""

@app.get("/")
async def root():
    return {"message": "OHSE Training & Incident Reporting API"}

@app.get("/api/health")
async def health_check():
    return {"status": "healthy"}

# Exception handler
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail},
    )

# Startup event: create admin user automatically if env vars provided
@app.on_event("startup")
def create_admin_user():
    admin_email = os.getenv("ADMIN_EMAIL", "").strip()
    admin_password = os.getenv("ADMIN_PASSWORD", "").strip()
    admin_fullname = os.getenv("ADMIN_FULLNAME", "Administrator").strip()
    if not admin_email or not admin_password:
        # nothing to do
        return

    db = SessionLocal()
    try:
        # import User model
        from app.models.user import User
        existing = db.query(User).filter(User.email == admin_email).first()
        if existing:
            print(f"Admin user '{admin_email}' already exists; skipping creation.")
            return
        # Create admin user
        hashed = get_password_hash(admin_password)
        new_admin = User(
            email=admin_email,
            hashed_password=hashed,
            full_name=admin_fullname,
            role="admin",
            is_active=True
        )
        db.add(new_admin)
        db.commit()
        print(f"Admin user created: {admin_email}")
    except Exception as exc:
        print("Error creating admin user on startup:", exc)
    finally:
        db.close()
    
print("=== GEMINI KEYS CHECK ===")
keys_found = []
for i in range(1, 5):
    key = os.getenv(f"GEMINI_KEY_{i}")
    if key:
        keys_found.append(f"GEMINI_KEY_{i}: FOUND (length {len(key)})")
    else:
        keys_found.append(f"GEMINI_KEY_{i}: MISSING")
print("\n".join(keys_found))
if not keys_found:
    print("No keys detected!")
print("==========================")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=int(os.getenv("PORT", 8000)), reload=True)
