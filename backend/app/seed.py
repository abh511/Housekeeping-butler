"""Ten made-up rooms to start with."""

from sqlmodel import Session, delete, select

from .models import BookingEvent, GuestRequest, Note, Room, RoomStatus, Task, TaskKind
from .services import hotel_today


def seed(session: Session) -> None:
    today = hotel_today()
    occupied, dirty, ready = RoomStatus.occupied, RoomStatus.dirty, RoomStatus.ready
    session.add_all(
        [
            Room(number="101", floor=1, status=occupied, guest_name="Priya Sharma"),
            Room(number="102", floor=1, status=occupied, guest_name="Daniel Okafor"),
            Room(number="103", floor=1, status=dirty, arrival_date=today),
            Room(number="104", floor=1, status=ready, arrival_date=today),
            Room(number="105", floor=1, status=occupied, guest_name="Mei Lin"),
            Room(number="201", floor=2, status=dirty),
            Room(number="202", floor=2, status=ready),
            Room(number="203", floor=2, status=occupied, guest_name="Carlos Ruiz"),
            Room(number="204", floor=2, status=dirty, arrival_date=today),
            Room(number="205", floor=2, status=ready),
        ]
    )
    cleaning = "Clean room after checkout"
    session.add_all(
        [
            Task(room_number="103", kind=TaskKind.cleaning, description=cleaning),
            Task(room_number="201", kind=TaskKind.cleaning, description=cleaning, assignee="Asha"),
            Task(room_number="204", kind=TaskKind.cleaning, description=cleaning),
        ]
    )
    session.commit()


def seed_if_empty(session: Session) -> None:
    if session.exec(select(Room)).first() is None:
        seed(session)


def reset(session: Session) -> None:
    """Put the demo back to its starting state."""
    for model in (Task, Note, GuestRequest, BookingEvent, Room):
        session.exec(delete(model))
    session.commit()
    seed(session)
