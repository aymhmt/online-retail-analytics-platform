import importlib
from pathlib import Path
from types import SimpleNamespace

from google import genai
from google.genai.errors import APIError

from api.services import ai_tools
from scripts import rag_config, sql_agent


def test_gemini_model_uses_supported_default_and_environment_override(monkeypatch):
    monkeypatch.delenv("VEGA_GEMINI_MODEL", raising=False)
    assert rag_config.get_gemini_model() == "gemini-2.5-flash"

    monkeypatch.setenv("VEGA_GEMINI_MODEL", "custom-model")
    assert rag_config.get_gemini_model() == "custom-model"


def test_sql_analyst_passes_model_to_gemini(monkeypatch):
    calls = []

    class FakeClient:
        class Models:
            @staticmethod
            def generate_content(**kwargs):
                calls.append(kwargs)
                return SimpleNamespace(text="SELECT 1")

        models = Models()

    class FakeSQLAgent:
        def __init__(self, llm):
            self.llm = llm

        def ask(self, question):
            self.llm("system prompt", question)
            return {
                "sql": "SELECT 1",
                "kolonlar": ["1"],
                "satirlar": [(1,)],
                "cevap": "Bir kayıt bulundu.",
            }

    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setenv("VEGA_GEMINI_MODEL", "gemini-2.5-flash")
    monkeypatch.setattr(genai, "Client", lambda api_key: FakeClient())
    monkeypatch.setattr(sql_agent, "SQLAgent", FakeSQLAgent)

    result = ai_tools._tool_sql("Kaç kayıt var?")

    assert result[0]["answer"] == "Bir kayıt bulundu."
    assert calls == [
        {
            "model": "gemini-2.5-flash",
            "contents": "system prompt\n\nKaç kayıt var?",
        }
    ]


def test_document_generation_falls_back_when_configured_model_returns_404(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    generator = importlib.import_module("generator")
    monkeypatch.setattr(generator, "get_gemini_model", lambda: "gemini-2.5-flash")
    calls = []

    class FakeModels:
        def generate_content(self, *, model, contents):
            calls.append(model)
            if model == "gemini-2.5-flash":
                raise APIError(
                    404,
                    {"error": {"message": "model unavailable", "status": "NOT_FOUND"}},
                )
            return SimpleNamespace(text="Yanıt")

    response = generator._generate_content(
        SimpleNamespace(models=FakeModels()),
        "prompt",
    )

    assert response.text == "Yanıt"
    assert calls == ["gemini-2.5-flash", "gemini-3.6-flash"]
