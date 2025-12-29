from typing import Optional
from pydantic import BaseModel

class ModuleBase(BaseModel):
    name: str
    slug: str
    version: Optional[str] = None
    description: Optional[str] = None

class ModuleCreate(ModuleBase):
    pass

class ModuleUpdate(BaseModel):
    name: Optional[str] = None
    version: Optional[str] = None
    description: Optional[str] = None

class ModuleOut(ModuleBase):
    id: int
    uploaded_by: Optional[str] = None
    storage_path: str
    created_at: Optional[str] = None
    updated_at: Optional[str] = None

    class Config:
        orm_mode = True
