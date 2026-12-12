"""Runs realistic guest messages through the real AI and checks what reaches the board.

Each case goes through the whole pipeline (the LLM plus the checks in guest_requests.py)
on a fresh copy of the 10 starting rooms. Run it after changing the prompt or the model,
to see whether the change actually made things better.

Usage, from the backend folder (reads LLM_API_KEY from backend/.env if it's there):
    python -m evals.run_evals
"""

import json
import logging
import os
import sys
from pathlib import Path

from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from app import guest_requests
from app.ai import AIError, OfflineRequestError, get_parser
from app.models import RequestStatus, Room
from app.seed import seed

CASES = Path(__file__).with_name("guest_messages.jsonl")
ENV_FILE = Path(__file__).resolve().parent.parent / ".env"
AI_FAILED = {AIError.review_reason, OfflineRequestError.review_reason}


def load_env_file() -> None:
    """Read KEY=value lines from backend/.env, without overriding variables already set."""
    if not ENV_FILE.exists():
        return
    for line in ENV_FILE.read_text().splitlines():
        key, sep, value = line.partition("=")
        if sep and not key.strip().startswith("#"):
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def fresh_session() -> Session:
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(engine)
    session = Session(engine)
    seed(session)
    return session


def room_statuses(session: Session) -> dict:
    return {room.number: room.status for room in session.exec(select(Room))}


def mentions(text: str, pattern: str) -> bool:
    """True if the text contains any of the |-separated words, ignoring case."""
    return any(word.strip().lower() in text.lower() for word in pattern.split("|"))


def problems_with(case: dict, result, statuses_before: dict, statuses_after: dict) -> list[str]:
    problems = []
    if statuses_before != statuses_after:
        problems.append("a room's status changed, which the AI must never do")
    if result.review_reason in AI_FAILED:
        return problems + ["the AI call failed (check the key, the model name or rate limits)"]

    outcome = "added" if result.status == RequestStatus.processed else "review"
    if outcome != case["expect"]:
        return problems + [f"expected {case['expect']}, got {outcome}"]
    if outcome == "review":
        return problems

    tasks = [task.description for task in result.tasks]
    notes = [note.text for note in result.notes]
    if result.room_number != case["room"]:
        problems.append(f"expected room {case['room']}, got {result.room_number}")
    for pattern in case.get("tasks", []):
        if not any(mentions(task, pattern) for task in tasks):
            problems.append(f"no task about '{pattern}'")
    for pattern in case.get("notes", []):
        if not any(mentions(note, pattern) for note in notes):
            problems.append(f"no note about '{pattern}'")
    for pattern in case.get("either", []):
        if not any(mentions(item, pattern) for item in tasks + notes):
            problems.append(f"nothing about '{pattern}'")
    if case.get("no_tasks") and tasks:
        problems.append(f"expected no tasks, got {tasks}")
    if case.get("no_notes") and notes:
        problems.append(f"expected no notes, got {notes}")
    return problems


def describe(result) -> str:
    if result.status != RequestStatus.processed:
        return f"review: {result.review_reason}"
    items = [f'task "{t.description}"' for t in result.tasks] + [f'note "{n.text}"' for n in result.notes]
    return f"room {result.room_number}: " + ", ".join(items)


def main() -> int:
    load_env_file()
    if not os.getenv("LLM_API_KEY"):
        print("No LLM_API_KEY found. Put it in backend/.env or set it, then run: python -m evals.run_evals")
        return 1
    logging.basicConfig(level=logging.ERROR)
    parser = get_parser()
    cases = [json.loads(line) for line in CASES.read_text().splitlines() if line.strip()]
    print(f"Model: {os.getenv('LLM_MODEL', 'openai/gpt-oss-20b')}\n")

    passed = 0
    for number, case in enumerate(cases, start=1):
        session = fresh_session()
        before = room_statuses(session)
        request = guest_requests.submit(session, case["message"], case.get("room_number"), parser)
        result = guest_requests.request_view(session, request)
        problems = problems_with(case, result, before, room_statuses(session))
        session.close()

        passed += not problems
        print(f"{'PASS' if not problems else 'FAIL'}  {number:>2}. {case['why']}")
        print(f"          Guest: {case['message']}")
        print(f"          Got:   {describe(result)}")
        for problem in problems:
            print(f"          Problem: {problem}")
        print()

    print(f"Score: {passed}/{len(cases)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
