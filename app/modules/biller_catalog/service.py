from sqlalchemy.orm import Session

from app.core.events import DomainEvent, event_bus
from app.modules.biller_catalog.models import Biller, BillerService
from app.modules.biller_catalog.repository import biller_repository


class BillerCatalogService:
    def get_billers(self, db: Session, active_only: bool = False) -> list[Biller]:
        billers = biller_repository.get_billers(db)
        if active_only:
            billers = [biller for biller in billers if biller.is_active]
        return billers

    def get_biller_by_code(self, db: Session, code: str) -> Biller | None:
        return biller_repository.get_biller_by_code(db, code.strip())

    def create_biller(self, db: Session, data: dict) -> Biller:
        normalized_code = data["code"].strip().casefold()
        existing_billers = biller_repository.get_billers(db)

        for biller in existing_billers:
            if biller.code.strip().casefold() == normalized_code:
                raise ValueError("Biller code already exists")

        clean_data = {**data, "code": data["code"].strip(), "name": data["name"].strip()}
        biller = biller_repository.create_biller(db, clean_data)

        event_bus.publish(
            DomainEvent(
                event_type="BillerCreated",
                producer="biller_catalog",
                correlation_id=biller.code,
                payload={
                    "biller_id": biller.id,
                    "name": biller.name,
                    "code": biller.code,
                },
            )
        )

        return biller

    def update_biller_status(
        self, db: Session, biller_id: int, is_active: bool
    ) -> Biller:
        biller = biller_repository.update_biller_status(db, biller_id, is_active)

        if not biller:
            raise ValueError("Biller not found")

        event_bus.publish(
            DomainEvent(
                event_type="BillerStatusChanged",
                producer="biller_catalog",
                correlation_id=biller.code,
                payload={
                    "biller_id": biller.id,
                    "is_active": biller.is_active,
                },
            )
        )

        return biller

    def get_services(
        self, db: Session, biller_id: int, active_only: bool = True
    ) -> list[BillerService]:
        biller = biller_repository.get_biller(db, biller_id)

        if not biller:
            raise ValueError("Biller not found")

        services = biller_repository.get_services(db, biller_id)

        if active_only:
            services = [service for service in services if service.is_active]

        return services

    def create_service(
        self, db: Session, biller_id: int, data: dict
    ) -> BillerService:
        biller = biller_repository.get_biller(db, biller_id)

        if not biller:
            raise ValueError("Biller not found")

        if not biller.is_active:
            raise ValueError("Cannot add service to disabled biller")

        if data["max_amount"] <= data["min_amount"]:
            raise ValueError("Maximum amount must be greater than minimum")

        existing_services = biller_repository.get_services(db, biller_id)
        service_name = data["name"].strip().casefold()

        for existing_service in existing_services:
            if existing_service.name.strip().casefold() == service_name:
                raise ValueError("Service name already exists")

        clean_data = {**data, "name": data["name"].strip()}
        service = biller_repository.create_service(db, biller_id, clean_data)

        event_bus.publish(
            DomainEvent(
                event_type="ServiceCreated",
                producer="biller_catalog",
                correlation_id=biller.code,
                payload={
                    "service_id": service.id,
                    "biller_id": service.biller_id,
                    "name": service.name,
                    "service_type": service.service_type,
                },
            )
        )

        return service

    def update_service_status(
        self, db: Session, service_id: int, is_active: bool
    ) -> BillerService:
        service = biller_repository.update_service_status(
            db, service_id, is_active
        )

        if not service:
            raise ValueError("Service not found")

        event_bus.publish(
            DomainEvent(
                event_type="ServiceStatusChanged",
                producer="biller_catalog",
                payload={
                    "service_id": service.id,
                    "biller_id": service.biller_id,
                    "is_active": service.is_active,
                },
            )
        )

        return service


catalog_service = BillerCatalogService()
