
import httpx

BILLER_TIMEOUT_SECONDS = 10

STATUS_RETRY_DELAYS_SECONDS = (
    60,
    300,
    900,
)


class BillerTimeoutError(TimeoutError):
    def __init__(self, operation):
        self.operation = operation
        super().__init__(
            f"Biller request timed out after "
            f"{BILLER_TIMEOUT_SECONDS} seconds: {operation}"
        )


def execute_with_timeout(request, operation):
    try:
        return request(timeout=BILLER_TIMEOUT_SECONDS)
    except httpx.TimeoutException as exc:
        raise BillerTimeoutError(operation) from exc


def get_status_retry_delays():
    return STATUS_RETRY_DELAYS_SECONDS
