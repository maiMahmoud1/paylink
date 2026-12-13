from app.modules.biller_catalog.repository import biller_repository


class BillerCatalogService:
    def get_billers(self, active_only=False):
        billers = biller_repository.get_billers()
        if active_only:
            billers = [b for b in billers if b["is_active"]]
        return billers

    def create_biller(self, data):
        if biller_repository.get_biller_by_code(data["code"]):
            raise ValueError("Biller code already exists")

        return biller_repository.create_biller(data)

    def update_biller_status(self, biller_id, is_active):
        biller = biller_repository.update_biller_status(
            biller_id, is_active
        )
        if not biller:
            raise ValueError("Biller not found")
        return biller

    def get_services(self, biller_id):
        biller = biller_repository.get_biller(biller_id)
        if not biller:
            raise ValueError("Biller not found")

        services = biller_repository.get_services(biller_id)

        if not biller["is_active"]:
            return []

        return [s for s in services if s["is_active"]]

    def create_service(self, biller_id, data):
        biller = biller_repository.get_biller(biller_id)

        if not biller:
            raise ValueError("Biller not found")

        if not biller["is_active"]:
            raise ValueError("Cannot add service to disabled biller")

        if data["max_amount"] < data["min_amount"]:
            raise ValueError("Maximum amount must be greater than minimum")

        return biller_repository.create_service(biller_id, data)

    def update_service_status(self, service_id, is_active):
        service = biller_repository.update_service_status(
            service_id, is_active
        )
        if not service:
            raise ValueError("Service not found")
        return service


catalog_service = BillerCatalogService()
