
import httpx
from app.integrations.biller_adapter import BillerAdapter

class ElectroCoAdapter(BillerAdapter):

    def __init__(self, client: httpx.Client):
        self.client = client

    def inquire_bill(self, fields):
        response = self.client.post("/api/v1/inquiries",json=fields)
        response.raise_for_status()
        return response.json()

    def send_payment(self, payment):
        response = self.client.post("/api/v1/payments",json=payment)
        response.raise_for_status()
        return response.json()

    def query_status(self, reference):
     response = self.client.get(f"/api/v1/payments/{reference}")
     response.raise_for_status()
     return response.json()