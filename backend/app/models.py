from datetime import date, datetime, timezone
from enum import Enum

from sqlmodel import Field, SQLModel


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class RoomStatus(str, Enum):
    occupied = "occupied"
    dirty = "dirty"
    ready = "ready"


class TaskKind(str, Enum):
    cleaning = "cleaning"
    guest_request = "guest_request"


class TaskStatus(str, Enum):
    open = "open"
    done = "done"


class RequestStatus(str, Enum):
    processed = "processed"  # the AI turned it into tasks and notes
    needs_review = "needs_review"  # unclear, or the AI failed: a person must look at it
    resolved = "resolved"  # a person handled it


class Room(SQLModel, table=True):
    number: str = Field(primary_key=True)
    floor: int
    status: RoomStatus
    guest_name: str | None = None
    arrival_date: date | None = None  # a guest is due to arrive on this date
    # When the latest change we applied to this room happened. Booking updates
    # that happened earlier than this are out of date and are ignored.
    last_change_at: datetime | None = None


class Task(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    room_number: str = Field(foreign_key="room.number", index=True)
    kind: TaskKind
    description: str
    status: TaskStatus = TaskStatus.open
    assignee: str | None = None
    created_at: datetime = Field(default_factory=utcnow)
    completed_at: datetime | None = None
    guest_request_id: int | None = Field(default=None, foreign_key="guestrequest.id")


class Note(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    room_number: str = Field(foreign_key="room.number", index=True)
    text: str
    created_at: datetime = Field(default_factory=utcnow)
    guest_request_id: int | None = Field(default=None, foreign_key="guestrequest.id")


class GuestRequest(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    message: str
    room_number: str | None = Field(default=None, foreign_key="room.number")
    # A request starts in review and only leaves it once it has been handled,
    # so nothing is lost if the AI call fails or the server stops halfway.
    status: RequestStatus = RequestStatus.needs_review
    review_reason: str | None = None
    created_at: datetime = Field(default_factory=utcnow)


class BookingEvent(SQLModel, table=True):
    """A booking update we have received, kept so that repeats can be ignored."""

    event_id: str = Field(primary_key=True)
    type: str
    room_number: str
    occurred_at: datetime
    outcome: str
    received_at: datetime = Field(default_factory=utcnow)
