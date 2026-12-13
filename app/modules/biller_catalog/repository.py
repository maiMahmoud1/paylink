class BillerRepository:
    def __init__(self):
        self.billers = {}
        self.services = {}
        self.next_biller_id = 1
        self.next_service_id = 1

    def get_billers(self):
        return list(self.billers.values())

    def get_biller(self, biller_id):
        return self.billers.get(biller_id)

    def get_biller_by_code(self, code):
        for biller in self.billers.values():
            if biller["code"] == code:
                return biller
        return None

    def create_biller(self, data):
        biller = {
            "id": self.next_biller_id,
            **data,
            "is_active": True
        }
        self.billers[self.next_biller_id] = biller
        self.next_biller_id += 1
        return biller

    def update_biller_status(self, biller_id, is_active):
        biller = self.get_biller(biller_id)
        if biller:
            biller["is_active"] = is_active
        return biller

    def get_services(self, biller_id):
        return [
            service for service in self.services.values()
            if service["biller_id"] == biller_id
        ]

    def create_service(self, biller_id, data):
        service = {
            "id": self.next_service_id,
            "biller_id": biller_id,
            **data,
            "is_active": True
        }
        self.services[self.next_service_id] = service
        self.next_service_id += 1
        return service

    def update_service_status(self, service_id, is_active):
        service = self.services.get(service_id)
        if service:
            service["is_active"] = is_active
        return service


biller_repository = BillerRepository()
