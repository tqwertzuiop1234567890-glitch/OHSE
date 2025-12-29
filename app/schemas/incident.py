from pydantic import BaseModel
from typing import Optional
from datetime import datetime

class IncidentReportBase(BaseModel):
    title: str
    description: str
    type: str
    severity: str = "low"
    location: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None

class IncidentReportCreate(IncidentReportBase):
    pass

class IncidentReportUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    severity: Optional[str] = None
    status: Optional[str] = None
    assigned_to: Optional[int] = None
    resolution: Optional[str] = None

class IncidentReport(IncidentReportBase):
    id: int
    user_id: int
    status: str
    image_path: Optional[str] = None
    assigned_to: Optional[int] = None
    resolution: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None
    resolved_at: Optional[datetime] = None

    class Config:
        orm_mode = True
