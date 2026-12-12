from fastapi import APIRouter, Depends, Response
from sqlmodel import Session

from . import guest_requests, seed, services
from .ai import GuestRequestParser, get_parser
from .db import get_session
from .models import RequestStatus
from .schemas import (
    Assign,
    BookingEventIn,
    BookingEventResult,
    CheckIn,
    GuestRequestIn,
    GuestRequestOut,
    Resolve,
    RoomOut,
    TaskOut,
)

router = APIRouter(prefix="/api")


# Rooms


@router.get("/rooms", response_model=list[RoomOut])
def list_rooms(session: Session = Depends(get_session)):
    return services.list_rooms(session)


@router.get("/rooms/{number}", response_model=RoomOut)
def get_room(number: str, session: Session = Depends(get_session)):
    return services.room_view(session, services.get_room(session, number))


@router.post("/rooms/{number}/check-out", response_model=RoomOut)
def check_out(number: str, session: Session = Depends(get_session)):
    """The guest leaves: the room becomes dirty and gets a cleaning task."""
    room = services.get_room(session, number)
    services.check_out(session, room)
    return services.room_view(session, room)


@router.post("/rooms/{number}/check-in", response_model=RoomOut)
def check_in(number: str, body: CheckIn | None = None, session: Session = Depends(get_session)):
    room = services.get_room(session, number)
    services.check_in(session, room, body.guest_name if body else None)
    return services.room_view(session, room)


# Tasks and notes


@router.get("/cleaners", response_model=list[str])
def list_cleaners():
    return services.CLEANERS


@router.patch("/tasks/{task_id}", response_model=TaskOut)
def assign_task(task_id: int, body: Assign, session: Session = Depends(get_session)):
    task = services.get_task(session, task_id)
    services.assign(session, task, body.assignee)
    return task


@router.post("/tasks/{task_id}/complete", response_model=RoomOut)
def complete_task(task_id: int, session: Session = Depends(get_session)):
    """Completing a cleaning task makes the room ready. Returns the room."""
    task = services.get_task(session, task_id)
    services.complete_task(session, task)
    return services.room_view(session, services.get_room(session, task.room_number))


@router.delete("/notes/{note_id}", status_code=204)
def dismiss_note(note_id: int, session: Session = Depends(get_session)):
    services.dismiss_note(session, services.get_note(session, note_id))
    return Response(status_code=204)


# Guest requests (the AI feature)


@router.get("/guest-requests", response_model=list[GuestRequestOut])
def list_guest_requests(status: RequestStatus | None = None, session: Session = Depends(get_session)):
    requests = guest_requests.list_requests(session, status)
    return [guest_requests.request_view(session, r) for r in requests]


@router.post("/guest-requests", response_model=GuestRequestOut, status_code=201)
def submit_guest_request(
    body: GuestRequestIn,
    session: Session = Depends(get_session),
    parser: GuestRequestParser = Depends(get_parser),
):
    """Turn a guest's message into tasks and notes. Unclear requests go to staff review."""
    request = guest_requests.submit(session, body.message, body.room_number, parser)
    return guest_requests.request_view(session, request)


@router.post("/guest-requests/{request_id}/resolve", response_model=GuestRequestOut)
def resolve_guest_request(request_id: int, body: Resolve, session: Session = Depends(get_session)):
    request = guest_requests.get_request(session, request_id)
    guest_requests.resolve(session, request, body.action, body.room_number, body.text)
    return guest_requests.request_view(session, request)


# Booking updates (stretch goal)


@router.post("/booking-events", response_model=list[BookingEventResult])
def receive_booking_events(body: BookingEventIn | list[BookingEventIn], session: Session = Depends(get_session)):
    """Accepts one update or a list. Repeats and out-of-date updates are safely ignored."""
    events = body if isinstance(body, list) else [body]
    for event in events:
        services.get_room(session, event.room)  # reject the batch before applying any of it
    return [
        BookingEventResult(event_id=event.event_id, outcome=services.apply_booking_event(session, event))
        for event in events
    ]


# Demo


@router.post("/demo/reset", status_code=204)
def reset_demo(session: Session = Depends(get_session)):
    """Put the 10 rooms back to their starting state."""
    seed.reset(session)
    return Response(status_code=204)
