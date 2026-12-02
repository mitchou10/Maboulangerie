from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from jsonschema.exceptions import SchemaError
from jsonschema.validators import validator_for
from pydantic import AfterValidator, BaseModel, ConfigDict, Field, field_validator

ServiceStatus = Literal["healthy", "degraded", "down", "pending"]
# How a service gets its tasks: through Celery, or by a message on a broker queue (simple).
ServiceType = Literal["celery", "simple"]


def _check_json_schema(schema: dict) -> dict:
    """Refuses anything that isn't itself a valid JSON Schema (its own `$schema` picks the draft,
    2020-12 by default)."""
    try:
        validator_for(schema).check_schema(schema)
    except SchemaError as error:
        raise ValueError(f"Not a valid JSON Schema: {error.message}") from error
    return schema


# The contract of a service: what it takes (input) and gives back (output).
JsonSchema = Annotated[dict, AfterValidator(_check_json_schema)]


class Service(BaseModel):
    """What the public catalogue shows."""

    name: str
    description: str


class ServiceCreate(BaseModel):
    """Creating a service by hand (API only): usually a worker does it by registering."""

    name: str = Field(min_length=1, max_length=100)
    description: str = ""
    # The queue its workers consume; one queue can only belong to one service.
    queue: str | None = Field(default=None, min_length=1, max_length=100)
    type: ServiceType = "celery"


class ServiceUpdate(BaseModel):
    description: str | None = None


class TaskDefinition(BaseModel):
    """A kind of task a worker declares when it registers: how to point at it, and its contract."""

    name: str = Field(min_length=1, max_length=100, pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")
    description: str = Field(default="", max_length=1000)
    # JSON Schema documents: what `input` and `params` must look like, and what comes back.
    input_schema: JsonSchema | None = None
    params_schema: JsonSchema | None = None
    output_schema: JsonSchema | None = None


class TaskDefinitionUpdate(BaseModel):
    """Only the fields sent change; a schema set to null is removed (that is how a task gets to
    declare a new contract: workers can't replace one that differs)."""

    description: str | None = None
    input_schema: JsonSchema | None = None
    params_schema: JsonSchema | None = None
    output_schema: JsonSchema | None = None


class TaskDefinitionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str
    description: str
    input_schema: dict | None
    params_schema: dict | None
    output_schema: dict | None


class ServiceRead(BaseModel):
    id: UUID
    name: str
    description: str
    queue: str | None
    type: ServiceType
    # The kinds of task it runs, as declared by its workers.
    tasks: list[TaskDefinitionRead]
    # Instances that registered and answer a heartbeat now / that registered but went silent.
    alive_instances: int
    silent_instances: int
    status: ServiceStatus
    # When a worker first registered for this service; null while none has.
    registered_at: datetime | None
    last_seen_at: datetime | None
    created_at: datetime


class InstanceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    instance_id: str
    version: str
    info: dict
    started_at: datetime
    last_heartbeat_at: datetime
    alive: bool


class WorkerKeyCreate(BaseModel):
    label: str = Field(default="", max_length=100)
    # Limits the key to one service, by name. Empty: it works for any service.
    service_name: str | None = Field(default=None, max_length=100)
    # How long the key can register new instances: short by default (an hour). null = never.
    expires_in_seconds: int | None = Field(default=3600, ge=60, le=365 * 24 * 3600)


class WorkerKeyRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    label: str
    service_name: str | None
    prefix: str
    created_at: datetime
    expires_at: datetime | None
    last_used_at: datetime | None
    revoked_at: datetime | None


class WorkerKeyCreated(WorkerKeyRead):
    """Answer to creating a key: the only time the full key is ever returned."""

    key: str


class RegisterRequest(BaseModel):
    # The service this worker is an instance of: created on the spot if it does not exist yet.
    service: str = Field(min_length=1, max_length=100)
    # Used only when this registration creates the service (or the service has none yet).
    description: str = Field(default="", max_length=1000)
    # The queue this worker consumes, which the service owns: another service can't use it, and
    # neither can this one change it once set.
    queue: str = Field(min_length=1, max_length=100)
    # How the backend hands it tasks. The service keeps the type it first registered with.
    type: ServiceType = "celery"
    # The tasks this worker can run. The first worker to declare a task sets its contract; a worker
    # declaring a different one is refused, so the contract can't change by accident.
    tasks: list[TaskDefinition] = Field(default_factory=list, max_length=100)

    @field_validator("tasks")
    @classmethod
    def _names_are_unique(cls, tasks: list[TaskDefinition]) -> list[TaskDefinition]:
        names = [task.name.lower() for task in tasks]
        if len(names) != len(set(names)):
            raise ValueError("Two tasks have the same name")
        return tasks

    # Only to take an instance back after the backend forgot it: the backend gives the id.
    instance_id: str | None = Field(default=None, min_length=1, max_length=200)
    version: str = Field(default="", max_length=100)
    info: dict = Field(default_factory=dict)


class RegisterResponse(BaseModel):
    service: str
    instance_id: str
    heartbeat_interval_seconds: int
    alive_ttl_seconds: int


class HeartbeatRequest(BaseModel):
    instance_id: str


class ServiceAccessRead(BaseModel):
    """A service as seen by someone who may use it: no instance counts, just whether it works."""

    id: UUID
    name: str
    description: str
    type: ServiceType
    status: ServiceStatus


class MyServiceRead(ServiceAccessRead):
    tasks: list[TaskDefinitionRead]
    # The caller's groups that give them access to it.
    groups: list[str]


class ApiKeyCreate(BaseModel):
    label: str = Field(default="", max_length=100)
    # How long the key works: 30 days by default. null = never expires.
    expires_in_seconds: int | None = Field(default=30 * 24 * 3600, ge=60, le=365 * 24 * 3600)


class ApiKeyRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    label: str
    prefix: str
    created_at: datetime
    expires_at: datetime | None
    last_used_at: datetime | None
    revoked_at: datetime | None


class ApiKeyCreated(ApiKeyRead):
    """Answer to creating a key: the only time the full key is ever returned."""

    key: str
