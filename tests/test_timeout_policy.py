
import httpx
import pytest

from app.integrations.timeout_policy import (
    BILLER_TIMEOUT_SECONDS,
    BillerTimeoutError,
    execute_with_timeout,
    get_status_retry_delays,
)


def test_timeout_is_10_seconds():
    received = {}

    def request(timeout):
        received["timeout"] = timeout
        return "success"

    result = execute_with_timeout(request, "test request")

    assert result == "success"
    assert received["timeout"] == 10


def test_httpx_timeout_becomes_biller_timeout_error():
    def request(timeout):
        raise httpx.ReadTimeout("Request timed out")

    with pytest.raises(BillerTimeoutError) as exc_info:
        execute_with_timeout(request, "payment")

    assert exc_info.value.operation == "payment"


def test_http_error_is_not_converted_to_timeout():
    def request(timeout):
        raise httpx.HTTPStatusError(
            "Server error",
            request=httpx.Request("GET", "https://example.com"),
            response=httpx.Response(500),
        )

    with pytest.raises(httpx.HTTPStatusError):
        execute_with_timeout(request, "status query")


def test_status_retry_delays():
    assert get_status_retry_delays() == (60, 300, 900)


def test_timeout_constant():
    assert BILLER_TIMEOUT_SECONDS == 10
