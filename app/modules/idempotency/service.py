import hashlib
import json


class IdempotencyService:
    def __init__(self):
        self.requests = {}

    def process_request(self, user_id, key, request_body):
        request_hash = self._generate_hash(request_body)
        storage_key = (user_id, key)

        if storage_key in self.requests:
            saved_request = self.requests[storage_key]

            if saved_request["hash"] != request_hash:
                return {
                    "status": "conflict",
                    "message": "Idempotency key already used with a different request",
                    "result": {}
                }

            return {
                "status": "duplicate",
                "message": "Request already processed. Returning original result",
                "result": saved_request["result"]
            }

        # Temporary simulated payment result.
        result = {
            "payment_status": "initiated",
            "user_id": user_id,
            "request_body": request_body
        }

        self.requests[storage_key] = {
            "hash": request_hash,
            "result": result
        }

        return {
            "status": "created",
            "message": "Request processed successfully",
            "result": result
        }

    @staticmethod
    def _generate_hash(request_body):
        normalized = json.dumps(
            request_body,
            sort_keys=True,
            separators=(",", ":")
        )
        return hashlib.sha256(normalized.encode()).hexdigest()


idempotency_service = IdempotencyService()