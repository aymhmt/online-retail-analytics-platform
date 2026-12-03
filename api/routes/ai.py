import importlib
import os
import sys
from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, FiniteFloat

from api.services.retail_ai_tools import analyze_chart, route_question
from api.services.warehouse import PROJECT_ROOT
from scripts.rag_config import get_gemini_model

router = APIRouter(prefix="/ai", tags=["ai-analyst"])


class QuestionRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)


class ChartPoint(BaseModel):
    label: str = Field(min_length=1, max_length=80)
    value: FiniteFloat


class ChartAnalysisRequest(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    points: list[ChartPoint] = Field(min_length=1, max_length=120)
    data_source: str = Field(default="Dashboard grafiği", max_length=120)


@lru_cache(maxsize=1)
def _get_sql_agent():
    from scripts.retail_sql_agent import SQLAgent

    def generate_with_gemini(system: str, user: str) -> str:
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise RuntimeError("GEMINI_API_KEY yapılandırılmamış.")

        from google import genai

        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model=get_gemini_model(),
            contents=f"{system}\n\n{user}",
        )
        answer = (getattr(response, "text", None) or "").strip()
        if not answer:
            raise RuntimeError("Gemini boş yanıt döndürdü.")
        return answer

    return SQLAgent(llm=generate_with_gemini)


@router.post(
    "/sql",
    responses={
        422: {"description": "Soru veya SQL doğrulaması başarısız."},
        502: {"description": "SQL analisti isteği tamamlayamadı."},
        503: {"description": "AI servisi yapılandırılmamış veya kullanılamıyor."},
    },
)
def ask_sql_analyst(request: QuestionRequest):
    try:
        result = _get_sql_agent().ask(request.question.strip())
    except RuntimeError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except Exception:
        raise HTTPException(
            status_code=502,
            detail="SQL analisti isteği tamamlayamadı.",
        ) from None

    result["satirlar"] = [
        dict(zip(result["kolonlar"], row)) for row in result["satirlar"]
    ]
    return result


@router.post(
    "/documents",
    responses={
        422: {"description": "Soru doğrulaması başarısız."},
        502: {"description": "Doküman analisti isteği tamamlayamadı."},
        503: {"description": "AI servisi yapılandırılmamış veya kullanılamıyor."},
    },
)
def ask_document_analyst(request: QuestionRequest):
    scripts_directory = str(PROJECT_ROOT / "scripts")
    if scripts_directory not in sys.path:
        sys.path.insert(0, scripts_directory)

    try:
        retriever = importlib.import_module("retriever")
        generator = importlib.import_module("generator")
        results = retriever.search(request.question.strip())
        if not results:
            return {
                "cevap": retriever.NO_DOCUMENT_MESSAGE,
                "kaynaklar": [],
            }

        context = retriever.build_context(results)
        answer = generator.generate_answer(request.question.strip(), context)
        return {
            "cevap": answer,
            "kaynaklar": retriever.get_unique_sources(results),
        }
    except (ImportError, RuntimeError) as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except Exception:
        raise HTTPException(
            status_code=502,
            detail="Doküman analisti isteği tamamlayamadı.",
        ) from None


@router.post(
    "/chat",
    responses={
        404: {"description": "İstenen müşteri bulunamadı."},
        422: {"description": "Soru, sorgu veya model girdisi geçersiz."},
        502: {"description": "Seçilen analitik araç isteği tamamlayamadı."},
        503: {"description": "Gerekli AI/ML servisi yapılandırılmamış veya kullanılamıyor."},
    },
)
def chat_with_analyst(request: QuestionRequest):
    try:
        return route_question(request.question)
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except RuntimeError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except ImportError:
        raise HTTPException(status_code=503, detail="İstenen model veya AI bağımlılığı kurulu değil.") from None
    except Exception:
        raise HTTPException(status_code=502, detail="AI Analyst isteği tamamlayamadı.") from None


@router.post(
    "/analyze-chart",
    responses={422: {"description": "Grafik verisi geçersiz veya sınırları aşıyor."}},
)
def analyze_dashboard_chart(request: ChartAnalysisRequest):
    try:
        return analyze_chart(request.model_dump())
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error