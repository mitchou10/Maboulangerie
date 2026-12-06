"""What a worker measured of a task: energy, CO2, CPU, RAM, GPU (with CodeCarbon, through the SDK).

The measure is kept on the task, in readable columns (like its dates: it says nothing of what the
task carries) so that the dashboard can add it up in SQL. Measuring is an extra: whatever a worker
sends, a task is never refused or failed because of it.
"""

import logging
from typing import Any

from pydantic import ValidationError
from sqlalchemy import func

from app.models.task import Task
from app.schemas.tasks import EmissionsStats, TaskEmissions, TaskEmissionsRead

logger = logging.getLogger(__name__)

# What is kept in `Task.emissions_details`: what the dashboard does not add up.
DETAILS = (
    "duration_seconds",
    "cpu_power_watts",
    "ram_power_watts",
    "gpu_power_watts",
    "country_iso_code",
    "codecarbon_version",
)


def apply_emissions(task: Task, raw: Any) -> None:
    """Keeps the measure a worker sent on `task`. Nothing sent is nothing to do; a measure that is
    not valid (a negative or infinite number, a missing energy...) is ignored with a warning."""
    if raw is None:
        return
    try:
        measure = TaskEmissions.model_validate(raw)
    except ValidationError as error:
        # The fields that are wrong, not their values.
        fields = sorted(
            {".".join(str(part) for part in e["loc"]) or "(root)" for e in error.errors()}
        )
        logger.warning("Task %s: ignoring an invalid measure (%s)", task.id, ", ".join(fields))
        return
    task.energy_kwh = measure.energy_kwh
    task.emissions_kg = measure.emissions_kg
    task.cpu_energy_kwh = measure.cpu_energy_kwh
    task.ram_energy_kwh = measure.ram_energy_kwh
    task.gpu_energy_kwh = measure.gpu_energy_kwh
    task.cpu_utilisation_percent = measure.cpu_utilisation_percent
    task.ram_peak_bytes = measure.ram_peak_bytes
    task.emissions_estimated = measure.estimated
    dumped = measure.model_dump()
    task.emissions_details = {key: dumped[key] for key in DETAILS if dumped[key] is not None}


def read_emissions(task: Task) -> TaskEmissionsRead | None:
    """The whole measure of a task, or None when it has none."""
    if task.energy_kwh is None or task.emissions_kg is None:
        return None
    return TaskEmissionsRead(
        energy_kwh=task.energy_kwh,
        emissions_kg=task.emissions_kg,
        cpu_energy_kwh=task.cpu_energy_kwh,
        ram_energy_kwh=task.ram_energy_kwh,
        gpu_energy_kwh=task.gpu_energy_kwh,
        cpu_utilisation_percent=task.cpu_utilisation_percent,
        ram_peak_bytes=task.ram_peak_bytes,
        estimated=task.emissions_estimated,
        **(task.emissions_details or {}),
    )


def emission_aggregates() -> list:
    """The columns that add up the measures of a group of tasks (to select next to the group's
    own): `emissions_stats` reads them back. Sums and averages skip the tasks that have no measure,
    so those count for nothing, not for zero."""
    return [
        func.count(Task.energy_kwh).label("em_measured"),
        func.count(Task.id).filter(Task.emissions_estimated.is_(True)).label("em_estimated"),
        func.sum(Task.energy_kwh).label("em_energy"),
        func.sum(Task.emissions_kg).label("em_emissions"),
        func.sum(Task.cpu_energy_kwh).label("em_cpu"),
        func.sum(Task.ram_energy_kwh).label("em_ram"),
        func.sum(Task.gpu_energy_kwh).label("em_gpu"),
        func.avg(Task.energy_kwh).label("em_avg_energy"),
        func.avg(Task.emissions_kg).label("em_avg_emissions"),
        func.avg(Task.cpu_utilisation_percent).label("em_avg_cpu_load"),
        func.percentile_cont(0.95).within_group(Task.ram_peak_bytes).label("em_p95_ram"),
        func.max(Task.ram_peak_bytes).label("em_max_ram"),
    ]


def emissions_stats(row: Any) -> EmissionsStats:
    """The stats of a row that selected `emission_aggregates()`."""
    return EmissionsStats(
        measured=row.em_measured,
        estimated=row.em_estimated,
        energy_kwh=row.em_energy or 0,
        emissions_kg=row.em_emissions or 0,
        cpu_energy_kwh=row.em_cpu or 0,
        ram_energy_kwh=row.em_ram or 0,
        gpu_energy_kwh=row.em_gpu or 0,
        average_energy_kwh=row.em_avg_energy,
        average_emissions_kg=row.em_avg_emissions,
        average_cpu_utilisation_percent=row.em_avg_cpu_load,
        p95_ram_peak_bytes=row.em_p95_ram,
        max_ram_peak_bytes=row.em_max_ram,
    )
