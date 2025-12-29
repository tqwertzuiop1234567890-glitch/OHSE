from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
from app.database import get_db
from app import models, schemas
from app.auth import get_current_active_user, get_current_supervisor_user

router = APIRouter()

@router.get("/", response_model=List[schemas.IncidentReport])
def read_incidents(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user)
):
    if current_user.role in ["admin", "supervisor"]:
        incidents = db.query(models.IncidentReport).offset(skip).limit(limit).all()
    else:
        incidents = db.query(models.IncidentReport).filter(
            models.IncidentReport.user_id == current_user.id
        ).offset(skip).limit(limit).all()
    
    return incidents

@router.get("/{incident_id}", response_model=schemas.IncidentReport)
def read_incident(
    incident_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user)
):
    incident = db.query(models.IncidentReport).filter(models.IncidentReport.id == incident_id).first()
    if incident is None:
        raise HTTPException(status_code=404, detail="Incident not found")
    
    if current_user.role not in ["admin", "supervisor"] and incident.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not enough permissions")
    
    return incident

@router.post("/", response_model=schemas.IncidentReport)
def create_incident(
    incident: schemas.IncidentReportCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user)
):
    db_incident = models.IncidentReport(
        **incident.dict(),
        user_id=current_user.id
    )
    db.add(db_incident)
    db.commit()
    db.refresh(db_incident)
    return db_incident

@router.put("/{incident_id}", response_model=schemas.IncidentReport)
def update_incident(
    incident_id: int,
    incident_update: schemas.IncidentReportUpdate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_supervisor_user)
):
    incident = db.query(models.IncidentReport).filter(models.IncidentReport.id == incident_id).first()
    if incident is None:
        raise HTTPException(status_code=404, detail="Incident not found")
    
    # If resolving the incident, set resolved_at
    if incident_update.status == "resolved" and incident.status != "resolved":
        incident_update.resolved_at = db.func.now()
    
    for field, value in incident_update.dict(exclude_unset=True).items():
        setattr(incident, field, value)
    
    db.commit()
    db.refresh(incident)
    return incident

@router.get("/stats/summary")
def get_incident_stats(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_supervisor_user)
):
    total_incidents = db.query(models.IncidentReport).count()
    open_incidents = db.query(models.IncidentReport).filter(
        models.IncidentReport.status == "open"
    ).count()
    in_progress_incidents = db.query(models.IncidentReport).filter(
        models.IncidentReport.status == "in_progress"
    ).count()
    resolved_incidents = db.query(models.IncidentReport).filter(
        models.IncidentReport.status == "resolved"
    ).count()
    
    # Count by type
    incident_types = db.query(
        models.IncidentReport.type,
        db.func.count(models.IncidentReport.id)
    ).group_by(models.IncidentReport.type).all()
    
    # Count by severity
    severity_counts = db.query(
        models.IncidentReport.severity,
        db.func.count(models.IncidentReport.id)
    ).group_by(models.IncidentReport.severity).all()
    
    return {
        "total": total_incidents,
        "open": open_incidents,
        "in_progress": in_progress_incidents,
        "resolved": resolved_incidents,
        "by_type": dict(incident_types),
        "by_severity": dict(severity_counts)
    }
