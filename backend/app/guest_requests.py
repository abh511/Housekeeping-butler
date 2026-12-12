"""Guest requests: from a typed message to tasks and notes on the board."""

import logging
import re

from sqlmodel import Session, select

from .ai import AIError, GuestRequestParser, ParsedRequest
from .errors import Conflict, Invalid, NotFound
from .models import GuestRequest, Note, RequestStatus, Room, RoomStatus, Task, TaskKind
from .schemas import GuestRequestOut, NoteOut, TaskOut
from .services import get_room

logger = logging.getLogger(__name__)


def get_request(session: Session, request_id: int) -> GuestRequest:
    request = session.get(GuestRequest, request_id)
    if request is None:
        raise NotFound(f"Guest request {request_id} doesn't exist.")
    return request


def request_view(session: Session, request: GuestRequest) -> GuestRequestOut:
    tasks = session.exec(select(Task).where(Task.guest_request_id == request.id)).all()
    notes = session.exec(select(Note).where(Note.guest_request_id == request.id)).all()
    return GuestRequestOut(
        id=request.id,
        message=request.message,
        room_number=request.room_number,
        status=request.status,
        review_reason=request.review_reason,
        created_at=request.created_at,
        tasks=[TaskOut.model_validate(t) for t in tasks],
        notes=[NoteOut.model_validate(n) for n in notes],
    )


def list_requests(session: Session, status: RequestStatus | None) -> list[GuestRequest]:
    query = select(GuestRequest).order_by(GuestRequest.created_at)
    if status is not None:
        query = query.where(GuestRequest.status == status)
    return list(session.exec(query).all())


def submit(session: Session, message: str, room_number: str | None, parser: GuestRequestParser) -> GuestRequest:
    if room_number is not None:
        get_room(session, room_number)

    # Save the message before calling the AI, so it can never be lost.
    request = GuestRequest(message=message, room_number=room_number, review_reason="Not processed yet.")
    session.add(request)
    session.commit()
    session.refresh(request)

    try:
        parsed = parser.parse(message)
    except AIError as exc:
        logger.warning("Guest request %s sent to review: %s", request.id, exc)
        return _send_to_review(session, request, exc.review_reason)

    room, problem = _check(session, parsed, room_number, message)
    if problem:
        return _send_to_review(session, request, problem)

    for item in parsed.items:
        if item.kind == "task":
            session.add(
                Task(room_number=room, kind=TaskKind.guest_request, description=item.text, guest_request_id=request.id)
            )
        else:
            session.add(Note(room_number=room, text=item.text, guest_request_id=request.id))
    request.room_number = room
    request.status = RequestStatus.processed
    request.review_reason = None
    session.add(request)
    session.commit()
    session.refresh(request)
    return request


def _check(
    session: Session, parsed: ParsedRequest, room_number: str | None, message: str
) -> tuple[str | None, str | None]:
    """Decide whether the AI's answer can go on the board.

    Returns (room, None) when it can, or (None, reason) when a person should look at it.
    """
    if parsed.unclear:
        return None, parsed.reason or "The AI wasn't sure what the guest wants."
    if not parsed.items:
        return None, "The AI found nothing for staff to do."

    mentioned = parsed.room.strip() if parsed.room else None
    if room_number:
        if mentioned and mentioned != room_number:
            return None, f"The message mentions room {mentioned}, but it was sent for room {room_number}."
        if get_room(session, room_number).status != RoomStatus.occupied:
            return None, f"No guest is staying in room {room_number}."
        return room_number, None

    rooms_in_message = sorted(
        room.number for room in session.exec(select(Room)) if re.search(rf"\b{re.escape(room.number)}\b", message)
    )
    if len(rooms_in_message) > 1:
        return None, f"The message mentions more than one room ({', '.join(rooms_in_message)})."
    if not mentioned:
        return None, "The message doesn't say which room."
    # Guard against a made-up room: the number must really appear in the message.
    if not re.search(rf"\b{re.escape(mentioned)}\b", message):
        return None, f"The AI suggested room {mentioned}, but the message doesn't mention it."
    room = session.get(Room, mentioned)
    if room is None:
        return None, f"The message mentions room {mentioned}, which doesn't exist."
    if room.status != RoomStatus.occupied:
        return None, f"The message mentions room {mentioned}, but no guest is staying there."
    return mentioned, None


def _send_to_review(session: Session, request: GuestRequest, reason: str) -> GuestRequest:
    request.status = RequestStatus.needs_review
    request.review_reason = reason
    session.add(request)
    session.commit()
    session.refresh(request)
    return request


def resolve(session: Session, request: GuestRequest, action: str, room_number: str | None, text: str | None) -> None:
    """A person handles a request from the review list: add it as a task or note, or dismiss it."""
    if request.status != RequestStatus.needs_review:
        raise Conflict("This request has already been handled.")
    if action != "dismiss":
        if not room_number:
            raise Invalid("Choose a room.")
        if not text:
            raise Invalid("Enter the task or note text.")
        room = get_room(session, room_number)
        if action == "task":
            session.add(
                Task(room_number=room.number, kind=TaskKind.guest_request, description=text, guest_request_id=request.id)
            )
        else:
            session.add(Note(room_number=room.number, text=text, guest_request_id=request.id))
        request.room_number = room.number
    request.status = RequestStatus.resolved
    request.review_reason = None
    session.add(request)
    session.commit()
