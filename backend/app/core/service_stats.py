"""Services with how many of their instances answer: shared by every list of services."""

from sqlalchemy import func, select

from app.core.registry import alive_cutoff, forget_cutoff, service_status
from app.models.service import Service, ServiceInstance


def service_stats_statement():
    """Each service with its alive instances, its known ones (not yet forgotten) and the last
    heartbeat. Silent instances = known - alive."""
    alive_at, forget_at = alive_cutoff(), forget_cutoff()
    return (
        select(
            Service,
            func.count(ServiceInstance.id)
            .filter(ServiceInstance.last_heartbeat_at >= alive_at)
            .label("alive"),
            func.count(ServiceInstance.id)
            .filter(ServiceInstance.last_heartbeat_at >= forget_at)
            .label("known"),
            func.max(ServiceInstance.last_heartbeat_at)
            .filter(ServiceInstance.last_heartbeat_at >= forget_at)
            .label("last_seen"),
        )
        .outerjoin(ServiceInstance, ServiceInstance.service_id == Service.id)
        .group_by(Service.id)
    )


def silent_of(row) -> int:
    return row.known - row.alive


def status_of(row) -> str:
    """The status word of one row of `service_stats_statement`."""
    return service_status(
        alive=row.alive, silent=silent_of(row), registered=row.Service.registered_at is not None
    )
