import os

import httpx

from app.integrations.aquaco_adapter import AquaCoAdapter
from app.integrations.electroco_adapter import ElectroCoAdapter
from app.integrations.electroco_v2_adapter import ElectroCoV2Adapter
from app.integrations.topupnet_adapter import TopUpNetAdapter

from .biller_router import BillerRouter
from .biller_wrapper import BillerClientWrapper


def build_biller_router(
    *,
    electroco_client: httpx.Client,
    aquaco_client: httpx.Client,
    topupnet_client: httpx.Client,
    electroco_version: str = "v2",
    electroco_api_key: str = "",
    electroco_secret_key: str = "",
) -> BillerRouter:
    """Builds the router from already-created HTTP clients (easy to inject mocks in tests)."""
    if electroco_version.lower() == "v1":
        electroco = ElectroCoAdapter(electroco_client)
    else:
        electroco = ElectroCoV2Adapter(
            electroco_client,
            api_key=electroco_api_key,
            secret_key=electroco_secret_key,
        )

    return BillerRouter(
        {
            "ELECTROCO": BillerClientWrapper(electroco),
            "AQUACO": BillerClientWrapper(AquaCoAdapter(aquaco_client)),
            "TOPUPNET": BillerClientWrapper(TopUpNetAdapter(topupnet_client)),
        }
    )


def build_biller_router_from_env() -> BillerRouter:
    """Uses the same hosts/ports as docker-compose (electroco:8001, aquaco:8002, topupnet:8003)."""
    return build_biller_router(
        electroco_client=httpx.Client(base_url=os.getenv("ELECTROCO_BASE_URL", "http://electroco:8001")),
        aquaco_client=httpx.Client(base_url=os.getenv("AQUACO_BASE_URL", "http://aquaco:8002")),
        topupnet_client=httpx.Client(base_url=os.getenv("TOPUPNET_BASE_URL", "http://topupnet:8003")),
        electroco_version=os.getenv("ELECTROCO_API_VERSION", "v2"),
        electroco_api_key=os.getenv("ELECTROCO_API_KEY", ""),
        electroco_secret_key=os.getenv("ELECTROCO_SECRET_KEY", ""),
    )
