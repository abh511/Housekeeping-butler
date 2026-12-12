"""Shapes of the data the API accepts and returns."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from .models import RequestStatus, RoomStatus, TaskKind, TaskStatus


class Schema(BaseModel):
    model_config = ConfigDict(from_attributes=True, str_strip_whitespace=True)


class TaskOut(Schema):
    id: int
    room_number: str
    kind: TaskKind
    description: str
    status: TaskStatus
    assignee: str | None
    created_at: datetime


class NoteOut(Schema):
    id: int
    room_number: str
    text: str
    created_at: datetime


class RoomOut(Schema):
    number: str
    floor: int
    status: RoomStatus
    guest_name: str | None
    arriving_today: bool
    tasks: list[TaskOut]  # open tasks only
    notes: list[NoteOut]


class CheckIn(Schema):
    guest_name: str | None = Field(default=None, max_length=80)


class Assign(Schema):
    assignee: str | None = Field(description="A cleaner's name, or null to unassign.")


class GuestRequestIn(Schema):
    message: str = Field(min_length=1, max_length=500)
    room_number: str | None = Field(default=None, description="Leave empty if the message says the room.")


class GuestRequestOut(Schema):
    id: int
    message: str
    room_number: str | None
    status: RequestStatus
    review_reason: str | None
    created_at: datetime
    tasks: list[TaskOut]
    notes: list[NoteOut]


class Resolve(Schema):
    action: Literal["task", "note", "dismiss"]
    room_number: str | None = None
    text: str | None = Field(default=None, max_length=200)


class BookingEventIn(Schema):
    event_id: str = Field(min_length=1)
    type: Literal["checkout", "checkin"]
    room: str
    occurred_at: datetime
    guest_name: str | None = Field(default=None, max_length=80)


class BookingEventResult(Schema):
    event_id: str
    outcome: Literal["applied", "duplicate", "stale"]
