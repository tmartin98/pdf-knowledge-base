from fastapi.testclient import TestClient

from app.main import create_app
from app.rag import LLMAnswer
from app.store import Store
from tests.fakes import keyword_embed, keyword_rerank
from tests.pdfs import make_pdf


def fake_llm(system: str, prompt: str) -> LLMAnswer:
    assert '<source id="1" document="alice.pdf" page="2">' in prompt
    return LLMAnswer(answer="Alice followed the White Rabbit.", sufficient=True, source_ids=[1])


def test_upload_then_ask_returns_sourced_answer(tmp_path):
    client = TestClient(create_app(Store(tmp_path, embed=keyword_embed, rerank=keyword_rerank), llm=fake_llm))
    alice = make_pdf(["Chapter one.", "Alice ran after the White Rabbit."])
    whale = make_pdf(["The ship chased the whale."])

    r = client.post(
        "/api/documents",
        files=[
            ("files", ("alice.pdf", alice, "application/pdf")),
            ("files", ("whale.pdf", whale, "application/pdf")),
            ("files", ("notes.pdf", b"not a pdf", "application/pdf")),
        ],
    )
    assert r.status_code == 200
    assert [(x["document"], x["status"]) for x in r.json()] == [
        ("alice.pdf", "added"),
        ("whale.pdf", "added"),
        ("notes.pdf", "error"),
    ]

    r = client.post("/api/documents", files=[("files", ("alice-copy.pdf", alice, "application/pdf"))])
    assert r.json()[0]["status"] == "duplicate"

    docs = client.get("/api/documents").json()
    assert sorted(d["document"] for d in docs) == ["alice.pdf", "whale.pdf"]

    r = client.post("/api/chat", json={"question": "Who did Alice follow? Was it the rabbit?"})
    assert r.status_code == 200
    assert r.json() == {
        "answer": "Alice followed the White Rabbit.",
        "sufficient": True,
        "sources": [{"document": "alice.pdf", "page": 2, "text": "Alice ran after the White Rabbit."}],
    }


def test_empty_question_is_rejected(tmp_path):
    client = TestClient(create_app(Store(tmp_path, embed=keyword_embed, rerank=keyword_rerank), llm=fake_llm))
    assert client.post("/api/chat", json={"question": ""}).status_code == 422
