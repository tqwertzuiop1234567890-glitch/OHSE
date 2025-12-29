from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from fastapi.responses import JSONResponse, FileResponse
from sqlalchemy.orm import Session
import os
import shutil
import tempfile
from typing import List
from app.database import get_db
from app import models  # keep for type hints
from app.models.module import Module
from app.schemas.module import ModuleOut, ModuleUpdate
from app.auth import get_current_active_user
from app.utils.module_manager import is_allowed_filename, validate_and_extract_zip

router = APIRouter()

# Helper to determine modules dir and tmp dir
def _modules_base() -> str:
    return os.getenv("MODULES_DIR", "app/static/modules")

def _tmp_dir() -> str:
    return os.getenv("TMP_UPLOAD_DIR", "app/static/tmp")

# List modules
@router.get("/", response_model=List[ModuleOut])
def list_modules(db: Session = Depends(get_db), current_user: models.User = Depends(get_current_active_user)):
    modules = db.query(Module).order_by(Module.created_at.desc()).all()
    return [ModuleOut.from_orm(m) for m in modules]

# Get a single module
@router.get("/{module_id}", response_model=ModuleOut)
def get_module(module_id: int, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_active_user)):
    module = db.query(Module).filter(Module.id == module_id).first()
    if not module:
        raise HTTPException(status_code=404, detail="Module not found")
    return ModuleOut.from_orm(module)

# Admin-only upload endpoint (multipart form upload)
@router.post("/upload")
async def upload_module(file: UploadFile = File(...), db: Session = Depends(get_db), current_user: models.User = Depends(get_current_active_user)):
    if current_user.role not in ("admin", "supervisor"):
        raise HTTPException(status_code=403, detail="Admin permissions required")

    if not is_allowed_filename(file.filename):
        raise HTTPException(status_code=400, detail="Only .zip files are allowed for module upload")

    tmpdir = _tmp_dir()
    os.makedirs(tmpdir, exist_ok=True)
    tmp_path = os.path.join(tmpdir, f"upload_{next(tempfile._get_candidate_names())}.zip")

    # write uploaded file to tmp
    try:
        with open(tmp_path, "wb") as f:
            content = await file.read()
            f.write(content)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to save upload: {exc}")

    # Validate and extract
    try:
        modules_base = _modules_base()
        extracted_dir, manifest = validate_and_extract_zip(tmp_path, modules_base)
    except Exception as exc:
        # cleanup tmp
        try:
            os.remove(tmp_path)
        except Exception:
            pass
        raise HTTPException(status_code=400, detail=str(exc))

    # Save DB record (ensure slug uniqueness)
    slug = manifest.get("slug")
    existing = db.query(Module).filter(Module.slug == slug).first()
    if existing:
        try:
            shutil.rmtree(extracted_dir)
        except Exception:
            pass
        try:
            os.remove(tmp_path)
        except Exception:
            pass
        raise HTTPException(status_code=400, detail="Module with this slug already exists")

    new_module = Module(
        name=manifest.get("name"),
        slug=slug,
        description=manifest.get("description", ""),
        version=manifest.get("version", ""),
        uploaded_by=current_user.email,
        storage_path=os.path.abspath(extracted_dir)
    )
    db.add(new_module)
    db.commit()
    db.refresh(new_module)

    # cleanup tmp zip
    try:
        os.remove(tmp_path)
    except Exception:
        pass

    return JSONResponse(status_code=201, content=new_module.to_dict())

# Admin-only edit endpoint (partial update)
@router.patch("/{module_id}")
def edit_module(module_id: int, payload: ModuleUpdate, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_active_user)):
    if current_user.role not in ("admin", "supervisor"):
        raise HTTPException(status_code=403, detail="Admin permissions required")
    module = db.query(Module).filter(Module.id == module_id).first()
    if not module:
        raise HTTPException(status_code=404, detail="Module not found")

    if payload.name is not None:
        module.name = payload.name
    if payload.version is not None:
        module.version = payload.version
    if payload.description is not None:
        module.description = payload.description

    db.add(module)
    db.commit()
    db.refresh(module)
    return ModuleOut.from_orm(module)

# Download module as zip (admin-only)
@router.get("/{module_id}/download")
def download_module(module_id: int, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_active_user)):
    if current_user.role not in ("admin", "supervisor"):
        raise HTTPException(status_code=403, detail="Admin permissions required")
    module = db.query(Module).filter(Module.id == module_id).first()
    if not module:
        raise HTTPException(status_code=404, detail="Module not found")

    src_dir = module.storage_path
    if not os.path.exists(src_dir):
        raise HTTPException(status_code=404, detail="Module files not found on server")

    # Create a temporary zip of the module directory
    tmpdir = _tmp_dir()
    os.makedirs(tmpdir, exist_ok=True)
    zip_base = os.path.join(tmpdir, f"{module.slug}_export")
    archive_path = shutil.make_archive(zip_base, 'zip', src_dir)
    # Return the zip file
    return FileResponse(archive_path, media_type="application/zip", filename=os.path.basename(archive_path))

# List files under a module directory (admin-only)
@router.get("/{module_id}/files")
def list_module_files(module_id: int, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_active_user)):
    if current_user.role not in ("admin", "supervisor"):
        raise HTTPException(status_code=403, detail="Admin permissions required")
    module = db.query(Module).filter(Module.id == module_id).first()
    if not module:
        raise HTTPException(status_code=404, detail="Module not found")

    base = module.storage_path
    if not os.path.exists(base):
        raise HTTPException(status_code=404, detail="Module files not found on server")

    file_list = []
    for root, dirs, files in os.walk(base):
        for f in files:
            rel = os.path.relpath(os.path.join(root, f), base)
            file_list.append(rel)
    return {"files": file_list}

# Delete module and its files (admin-only)
@router.delete("/{module_id}")
def delete_module(module_id: int, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_active_user)):
    if current_user.role not in ("admin", "supervisor"):
        raise HTTPException(status_code=403, detail="Admin permissions required")
    module = db.query(Module).filter(Module.id == module_id).first()
    if not module:
        raise HTTPException(status_code=404, detail="Module not found")

    # Remove files
    try:
        if os.path.exists(module.storage_path):
            shutil.rmtree(module.storage_path)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to remove module files: {exc}")

    # Remove DB record
    try:
        db.delete(module)
        db.commit()
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to remove module record: {exc}")

    return {"detail": "Module deleted"}
