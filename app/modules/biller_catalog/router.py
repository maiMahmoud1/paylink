from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.modules.biller_catalog.models import (
    BillerCreate,
    BillerOut,
    BillerStatusUpdate,
    ServiceCreate,
    ServiceOut,
    ServiceStatusUpdate,
)
from app.modules.biller_catalog.service import catalog_service

router = APIRouter(prefix="/billers", tags=["Biller Catalog"])


@router.get("", response_model=list[BillerOut])
def get_billers(active_only: bool = False, db: Session = Depends(get_db)):
    return catalog_service.get_billers(db, active_only)


@router.post("", response_model=BillerOut, status_code=201)
def create_biller(data: BillerCreate, db: Session = Depends(get_db)):
    try:
        return catalog_service.create_biller(db, data.model_dump())
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@router.patch("/{biller_id}/status", response_model=BillerOut)
def update_biller_status(
    biller_id: int,
    data: BillerStatusUpdate,
    db: Session = Depends(get_db),
):
    try:
        return catalog_service.update_biller_status(
            db, biller_id, data.is_active
        )
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@router.get("/{biller_id}/services", response_model=list[ServiceOut])
def get_services(
    biller_id: int,
    active_only: bool = True,
    db: Session = Depends(get_db),
):
    try:
        return catalog_service.get_services(db, biller_id, active_only)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@router.post("/{biller_id}/services", response_model=ServiceOut, status_code=201)
def create_service(
    biller_id: int,
    data: ServiceCreate,
    db: Session = Depends(get_db),
):
    try:
        return catalog_service.create_service(db, biller_id, data.model_dump())
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@router.patch("/services/{service_id}/status", response_model=ServiceOut)
def update_service_status(
    service_id: int,
    data: ServiceStatusUpdate,
    db: Session = Depends(get_db),
):
    try:
        return catalog_service.update_service_status(
            db, service_id, data.is_active
        )
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
