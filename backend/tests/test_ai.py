import json

import httpx
import pytest
from openai import OpenAI

from app.ai import AIError, LLMParser


def parser_replying(status_code: int, content: str, seen: list) -> LLMParser:
    """An LLMParser whose HTTP calls get a canned reply instead of reaching the network."""

    def reply(request: httpx.Request) -> httpx.Response:
        seen.append(json.loads(request.content))
        body = {
            "id": "1",
            "object": "chat.completion",
            "created": 0,
            "model": "test",
            "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": content}}],
        }
        return httpx.Response(status_code, json=body)

    client = OpenAI(api_key="test", base_url="https://llm.test/v1", max_retries=0,
                    http_client=httpx.Client(transport=httpx.MockTransport(reply)))
    return LLMParser(client, "test-model")


def test_reads_the_models_json_answer_and_asks_for_strict_schema():
    seen = []
    answer = {"room": "101", "items": [{"kind": "task", "text": "Bring extra towels"}], "unclear": False, "reason": None}

    parsed = parser_replying(200, json.dumps(answer), seen).parse("Towels for 101 please")

    assert parsed.room == "101"
    assert parsed.items[0].text == "Bring extra towels"
    assert seen[0]["response_format"]["json_schema"]["strict"] is True


@pytest.mark.parametrize("status_code, content", [(200, "Sure! Here are your towels."), (500, "")])
def test_bad_answers_and_server_errors_raise_ai_error(status_code, content):
    with pytest.raises(AIError):
        parser_replying(status_code, content, []).parse("Towels please")


def test_configured_model_receives_even_an_offline_demo_phrase():
    from app.ai import RequestParser

    seen = []
    parser = RequestParser(parser_replying(500, "", seen))
    with pytest.raises(AIError):
        parser.parse("Room 102: towels and a dinner menu")
    assert seen[0]["messages"][-1]["content"] == "Room 102: towels and a dinner menu"
