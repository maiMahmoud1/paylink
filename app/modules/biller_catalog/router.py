from fastapi import APIRouter, HTTPException

from app.modules.biller_catalog.models import (
    BillerCreate,
    BillerStatusUpdate,
    ServiceCreate,
    ServiceStatusUpdate,
)
from app.modules.biller_catalog.service import catalog_service

router = APIRouter(prefix="/billers", tags=["Biller Catalog"])


@router.get("")
def get_billers(active_only: bool = False):
    return catalog_service.get_billers(active_only)


@router.post("", status_code=201)
def create_biller(data: BillerCreate):
    try:
        return catalog_service.create_biller(data.model_dump())
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))


@router.patch("/{biller_id}/status")
def update_biller_status(biller_id: int, data: BillerStatusUpdate):
    try:
        return catalog_service.update_biller_status(
            biller_id, data.is_active
        )
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error))


@router.get("/{biller_id}/services")
def get_services(biller_id: int, active_only: bool = True):
    try:
        return catalog_service.get_services(
            biller_id, active_only
        )
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error))


@router.post("/{biller_id}/services", status_code=201)
def create_service(biller_id: int, data: ServiceCreate):
    try:
        return catalog_service.create_service(
            biller_id, data.model_dump()
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))


@router.patch("/services/{service_id}/status")
def update_service_status(service_id: int, data: ServiceStatusUpdate):
    try:
        return catalog_service.update_service_status(
            service_id, data.is_active
        )
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error))
