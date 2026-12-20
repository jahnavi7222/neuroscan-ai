import httpx

from app import chat
from app.config import Settings

CHUNKS = [{"title": "Stages of Alzheimer's", "content": "Mild, moderate and severe stages ...",
           "source_url": "https://www.alz.org/stages", "source_name": "Alzheimer's Association"}]


def test_scrub_pii():
    s = chat.scrub_pii("My name is Ravi Kumar, email ravi@x.in, phone +91 98765 43210, MRN PT-000123, "
                       "aadhaar 1234 5678 9012")
    for secret in ("Ravi Kumar", "ravi@x.in", "98765", "PT-000123", "1234 5678 9012"):
        assert secret not in s, s


def test_fallback_when_no_llm():
    r = chat.answer("What are the stages?", lambda q: CHUNKS, Settings(llm_provider="none"), httpx.Client())
    assert r.used_fallback and r.provider == "kb-only"
    assert "[1]" in r.answer and r.citations[0]["url"] == "https://www.alz.org/stages"


def test_fallback_without_context():
    r = chat.answer("Tell me about cricket", lambda q: [], Settings(llm_provider="none"), httpx.Client())
    assert "don't have information" in r.answer and r.citations == []


def test_groq_call_and_prompt_contents():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["body"] = request.read().decode()
        seen["auth"] = request.headers["authorization"]
        return httpx.Response(200, json={"choices": [{"message": {"content": "Alzheimer's has stages [1]."}}]})

    s = Settings(llm_provider="groq", groq_api_key="gsk_test", groq_model="openai/gpt-oss-20b")
    report = {"final_class": "MildDemented", "prediction": {"predicted_class": "MildDemented", "confidence": 0.7}}
    r = chat.answer("Explain my report, I'm Sita Devi", lambda q: CHUNKS, s,
                    httpx.Client(transport=httpx.MockTransport(handler)), report=report)
    assert r.answer == "Alzheimer's has stages [1]." and not r.used_fallback
    assert seen["auth"] == "Bearer gsk_test"
    assert "never recommend, start, stop or dose medication" in seen["body"]
    assert "Mild Dementia" in seen["body"]          # report context included
    assert "Sita Devi" not in seen["body"]          # PII scrubbed before leaving the server


def test_llm_error_falls_back():
    def handler(request):
        return httpx.Response(429, json={"error": "rate limited"})

    s = Settings(llm_provider="groq", groq_api_key="k")
    r = chat.answer("q", lambda q: CHUNKS, s, httpx.Client(transport=httpx.MockTransport(handler)))
    assert r.used_fallback and r.answer.startswith(chat.FALLBACK_INTRO)
