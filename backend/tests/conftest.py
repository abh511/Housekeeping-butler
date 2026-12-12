import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from app.ai import AIError, ParsedRequest, get_parser
from app.db import get_session
from app.main import app
from app.seed import seed


class FakeParser:
    """Stands in for the LLM in tests: returns a fixed answer, or fails."""

    def __init__(self):
        self.answer: ParsedRequest | None = None
        self.error: str | None = None

    def parse(self, message: str) -> ParsedRequest:
        if self.error:
            raise AIError(self.error)
        return self.answer


@pytest.fixture
def session():
    # A fresh in-memory database with the 10 starting rooms for every test.
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        seed(session)
        yield session


@pytest.fixture
def parser():
    return FakeParser()


@pytest.fixture
def client(session, parser):
    app.dependency_overrides[get_session] = lambda: session
    app.dependency_overrides[get_parser] = lambda: parser
    yield TestClient(app)
    app.dependency_overrides.clear()


def room(client, number):
    response = client.get(f"/api/rooms/{number}")
    assert response.status_code == 200
    return response.json()
