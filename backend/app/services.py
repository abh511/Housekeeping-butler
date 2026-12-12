"""How rooms, tasks and notes change. The API routes call these functions."""

import os
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, delete, select

from .errors import Conflict, Invalid, NotFound
from .models import BookingEvent, Note, Room, RoomStatus, Task, TaskKind, TaskStatus, utcnow
from .schemas import BookingEventIn, NoteOut, RoomOut, TaskOut

CLEANERS = ["Asha", "Ravi", "Meera", "Joseph"]
HOTEL_TIMEZONE = ZoneInfo(os.getenv("HOTEL_TIMEZONE", "Asia/Kolkata"))


def hotel_today() -> date:
    return datetime.now(HOTEL_TIMEZONE).date()


# Reading


def get_room(session: Session, number: str) -> Room:
    room = session.get(Room, number)
    if room is None:
        raise NotFound(f"Room {number} doesn't exist.")
    return room


def get_task(session: Session, task_id: int) -> Task:
    task = session.get(Task, task_id)
    if task is None:
        raise NotFound(f"Task {task_id} doesn't exist.")
    return task


def get_note(session: Session, note_id: int) -> Note:
    note = session.get(Note, note_id)
    if note is None:
        raise NotFound(f"Note {note_id} doesn't exist.")
    return note


def room_views(session: Session, rooms: list[Room]) -> list[RoomOut]:
    """Rooms with their open tasks and notes, ready to send to the board."""
    numbers = [room.number for room in rooms]
    tasks = session.exec(
        select(Task).where(Task.room_number.in_(numbers), Task.status == TaskStatus.open).order_by(Task.id)
    ).all()
    notes = session.exec(select(Note).where(Note.room_number.in_(numbers)).order_by(Note.id)).all()
    today = hotel_today()
    return [
        RoomOut(
            number=room.number,
            floor=room.floor,
            status=room.status,
            guest_name=room.guest_name,
            arriving_today=room.arrival_date == today,
            tasks=[TaskOut.model_validate(t) for t in tasks if t.room_number == room.number],
            notes=[NoteOut.model_validate(n) for n in notes if n.room_number == room.number],
        )
        for room in rooms
    ]


def list_rooms(session: Session) -> list[RoomOut]:
    """All rooms. Rooms with a guest arriving today come first, then by number."""
    rooms = session.exec(select(Room)).all()
    today = hotel_today()
    rooms = sorted(rooms, key=lambda room: (room.arrival_date != today, room.number))
    return room_views(session, rooms)


def room_view(session: Session, room: Room) -> RoomOut:
    return room_views(session, [room])[0]


# Room lifecycle: occupied -> dirty -> ready -> occupied


def _open_cleaning_task(session: Session, room_number: str) -> Task | None:
    return session.exec(
        select(Task).where(
            Task.room_number == room_number,
            Task.kind == TaskKind.cleaning,
            Task.status == TaskStatus.open,
        )
    ).first()


def _vacate(session: Session, room: Room, at: datetime) -> None:
    """The guest has left: the room needs cleaning and their notes no longer apply."""
    room.status = RoomStatus.dirty
    room.guest_name = None
    room.last_change_at = at
    session.exec(delete(Note).where(Note.room_number == room.number))
    if _open_cleaning_task(session, room.number) is None:
        session.add(Task(room_number=room.number, kind=TaskKind.cleaning, description="Clean room after checkout"))
    session.add(room)


def check_out(session: Session, room: Room) -> None:
    if room.status != RoomStatus.occupied:
        raise Conflict(f"Room {room.number} is {room.status.value}. Only occupied rooms can be checked out.")
    _vacate(session, room, utcnow())
    session.commit()


def check_in(session: Session, room: Room, guest_name: str | None) -> None:
    if room.status != RoomStatus.ready:
        raise Conflict(f"Room {room.number} is {room.status.value}. Only ready rooms can be checked in.")
    room.status = RoomStatus.occupied
    room.guest_name = guest_name or None
    room.arrival_date = None
    room.last_change_at = utcnow()
    session.add(room)
    session.commit()


def assign(session: Session, task: Task, assignee: str | None) -> None:
    if assignee is not None and assignee not in CLEANERS:
        raise Invalid(f"'{assignee}' isn't one of our cleaners: {', '.join(CLEANERS)}.")
    if task.status == TaskStatus.done:
        raise Conflict("This task is already done.")
    task.assignee = assignee
    session.add(task)
    session.commit()


def complete_task(session: Session, task: Task) -> None:
    if task.status == TaskStatus.done:
        raise Conflict("This task is already done.")
    task.status = TaskStatus.done
    task.completed_at = utcnow()
    session.add(task)
    room = get_room(session, task.room_number)
    # Only a cleaned dirty room becomes ready. If a guest has moved in meanwhile, it stays occupied.
    if task.kind == TaskKind.cleaning and room.status == RoomStatus.dirty:
        room.status = RoomStatus.ready
        session.add(room)
    session.commit()


def dismiss_note(session: Session, note: Note) -> None:
    session.delete(note)
    session.commit()


# Booking updates from the property management system (stretch goal)


def _as_utc(dt: datetime) -> datetime:
    """A time without a timezone is taken to be UTC."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def apply_booking_event(session: Session, event: BookingEventIn) -> str:
    """Apply one update. Repeats are ignored, and so are updates older than the room's latest change."""
    if session.get(BookingEvent, event.event_id) is not None:
        return "duplicate"

    room = get_room(session, event.room)
    occurred_at = _as_utc(event.occurred_at)

    if room.last_change_at is not None and occurred_at < room.last_change_at:
        outcome = "stale"
    else:
        outcome = "applied"
        if event.type == "checkout":
            if room.status == RoomStatus.occupied:
                _vacate(session, room, occurred_at)
            else:
                room.last_change_at = occurred_at  # already vacated: nothing to redo
        else:  # checkin
            room.status = RoomStatus.occupied
            room.guest_name = event.guest_name or room.guest_name
            room.arrival_date = None
            room.last_change_at = occurred_at
        session.add(room)

    session.add(
        BookingEvent(
            event_id=event.event_id,
            type=event.type,
            room_number=event.room,
            occurred_at=occurred_at,
            outcome=outcome,
        )
    )
    try:
        session.commit()
    except IntegrityError:
        # The same event arrived at the same moment in another request and won the race.
        session.rollback()
        return "duplicate"
    return outcome
