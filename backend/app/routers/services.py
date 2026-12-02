from fastapi import APIRouter

from app.schemas.services import Service

router = APIRouter(tags=["Services"])

# "Maboulangerie" is the project's theme, not its purpose: each entry is a reusable technical
# service (its own worker/<name>/ under docker-compose), not a bakery business feature. Static
# for now - turn this into a real catalogue (service discovery, feature flags...) as more workers
# are added.
AVAILABLE_SERVICES: list[Service] = [
    Service(
        name="OCR",
        description=(
            "Extraction de texte à partir de documents scannés ou de photos "
            "(factures, bons de livraison)."
        ),
    ),
]


@router.get("/services", summary="List available services (public)", response_model=list[Service])
def list_services() -> list[Service]:
    return AVAILABLE_SERVICES
