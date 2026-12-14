
from app.core.events import DomainEvent, event_bus
from app.modules.biller_catalog.repository import biller_repository


class BillerCatalogService:
    def get_billers(self, active_only=False):
        billers = biller_repository.get_billers()

        if active_only:
            billers = [
                biller for biller in billers
                if biller["is_active"]
            ]

        return billers

    def create_biller(self, data):
        existing_billers = biller_repository.get_billers()

        normalized_code = data["code"].strip().casefold()

        for biller in existing_billers:
            if biller["code"].strip().casefold() == normalized_code:
                raise ValueError("Biller code already exists")

        biller = biller_repository.create_biller(data)

        event_bus.publish(
            DomainEvent(
                event_type="BillerCreated",
                producer="biller_catalog",
                payload={
                    "biller_id": biller["id"],
                    "name": biller["name"],
                    "code": biller["code"]
                }
            )
        )

        return biller

    def update_biller_status(self, biller_id, is_active):
        biller = biller_repository.update_biller_status(
            biller_id, is_active
        )

        if not biller:
            raise ValueError("Biller not found")

        event_bus.publish(
            DomainEvent(
                event_type="BillerStatusChanged",
                producer="biller_catalog",
                payload={
                    "biller_id": biller["id"],
                    "is_active": biller["is_active"]
                }
            )
        )

        return biller

    def get_services(self, biller_id, active_only=True):
        biller = biller_repository.get_biller(biller_id)

        if not biller:
            raise ValueError("Biller not found")

        services = biller_repository.get_services(biller_id)

        if active_only:
            services = [
                service for service in services
                if service["is_active"]
            ]

        return services

    def create_service(self, biller_id, data):
        biller = biller_repository.get_biller(biller_id)

        if not biller:
            raise ValueError("Biller not found")

        if not biller["is_active"]:
            raise ValueError("Cannot add service to disabled biller")

        if data["max_amount"] <= data["min_amount"]:
            raise ValueError(
                "Maximum amount must be greater than minimum"
            )

        existing_services = biller_repository.get_services(biller_id)
        service_name = data["name"].strip().casefold()

        for existing_service in existing_services:
            if existing_service["name"].strip().casefold() == service_name:
                raise ValueError("Service name already exists")

        service = biller_repository.create_service(biller_id, data)

        event_bus.publish(
            DomainEvent(
                event_type="ServiceCreated",
                producer="biller_catalog",
                payload={
                    "service_id": service["id"],
                    "biller_id": service["biller_id"],
                    "name": service["name"]
                }
            )
        )

        return service

    def update_service_status(self, service_id, is_active):
        service = biller_repository.update_service_status(
            service_id, is_active
        )

        if not service:
            raise ValueError("Service not found")

        event_bus.publish(
            DomainEvent(
                event_type="ServiceStatusChanged",
                producer="biller_catalog",
                payload={
                    "service_id": service["id"],
                    "biller_id": service["biller_id"],
                    "is_active": service["is_active"]
                }
            )
        )

        return service


catalog_service = BillerCatalogService()
