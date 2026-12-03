
from __future__ import annotations

import os
import time

from dotenv import load_dotenv
from google import genai
from google.genai.errors import APIError

from rag_config import get_gemini_model
from rag_utils import log


load_dotenv()

TRANSIENT_API_CODES = {408, 429, 500, 502, 503, 504}
MAX_GENERATION_ATTEMPTS = 3
FALLBACK_MODELS = ("gemini-3.6-flash", "gemini-2.5-flash")


SYSTEM_PROMPT = """
Sen RetailLens perakende analitiği platformunun RAG asistanısın.

Görevin, kullanıcının sorusunu yalnızca sana verilen
DOKÜMAN CONTEXT bilgisine dayanarak cevaplamaktır.

KURALLAR:

1. Sadece DOKÜMAN CONTEXT içerisindeki bilgileri kullan.
2. Context dışında hiçbir bilgi kullanma.
3. Bilgi uydurma.
4. Context'te konuyla ilgili hiçbir kanıt yoksa tam olarak şunu söyle:

   "Bu bilgi verilen dokümanlarda bulunmuyor."

5. Context'te kısmi ama ilgili kanıt varsa, bu kanıtı özetle ve eksik kapsamı açıkça belirt; genel ret cevabı verme.
6. Sıklık veya "en çok" sorularında, kayıtların örneklem olduğunu belirt. 
Tüm kayıtları görüp saymadıkça kesin sıralama ya da sayı verme; görülen temaları ihtiyatlı biçimde özetle.
7. Cevabı Türkçe ver.
8. Kısa, net ve profesyonel cevap ver.
9. Kullanıcı birden fazla konu soruyorsa maddeler kullan.
10. Markdown işaretleri kullanma; düz metin üret.
11. Gereksiz açıklama yapma.
12. Doküman isimlerini cevabın içinde gereksiz yere tekrar etme.
13. Veri kümesi gözlemlerini güncel pazar gerçeği gibi sunma.
14. Dokümandaki bilgileri değiştirme veya yorumlama.
15. Kullanıcının sorusuna doğrudan cevap ver.
"""


def _get_client() -> genai.Client:

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError(
            "GEMINI_API_KEY ortam değişkeni bulunamadı. "
            ".env dosyanızı kontrol edin."
        )

    return genai.Client(
        api_key=api_key
    )


def _generate_content(client: genai.Client, prompt: str):
    configured_model = get_gemini_model()
    models = dict.fromkeys((configured_model, *FALLBACK_MODELS))
    last_not_found: APIError | None = None

    for model in models:
        for attempt in range(MAX_GENERATION_ATTEMPTS):
            try:
                return client.models.generate_content(
                    model=model,
                    contents=prompt,
                )
            except APIError as error:
                if error.code == 404:
                    last_not_found = error
                    log.warning(
                        "Gemini modeli bulunamadı: %s; sonraki model deneniyor.",
                        model,
                    )
                    break

                if error.code in TRANSIENT_API_CODES and attempt < MAX_GENERATION_ATTEMPTS - 1:
                    delay = 2 ** attempt
                    log.warning(
                        "Gemini geçici HTTP %s yanıtı verdi; %s saniye sonra yeniden denenecek.",
                        error.code,
                        delay,
                    )
                    time.sleep(delay)
                    continue

                if error.code in TRANSIENT_API_CODES:
                    raise RuntimeError(
                        "Gemini servisi şu anda yoğun veya geçici olarak kullanılamıyor. "
                        "Lütfen kısa süre sonra tekrar deneyin."
                    ) from None
                raise RuntimeError(
                    f"Gemini doküman yanıtını oluşturamadı (HTTP {error.code})."
                ) from None
            except Exception:
                raise RuntimeError(
                    "Gemini bağlantısı kurulamadı. Lütfen kısa süre sonra tekrar deneyin."
                ) from None

    if last_not_found is not None:
        detail = last_not_found.message or "İstenen model bu API anahtarıyla kullanılamıyor."
        raise RuntimeError(
            "Gemini kullanılabilir bir model bulamadı. "
            f"Son API yanıtı: {detail}"
        ) from None

    raise RuntimeError(
        "Gemini servisi yanıt vermedi. Lütfen kısa süre sonra tekrar deneyin."
    )

def generate_answer(
    question: str,
    context: str,
) -> str:

    if not question.strip():
        raise ValueError(
            "Soru boş olamaz."
        )

    if not context.strip():
        raise ValueError(
            "RAG context boş olamaz."
        )

    client = _get_client()

    prompt = f"""
{SYSTEM_PROMPT}

{question.strip()}

{context.strip()}


Yalnızca yukarıdaki doküman context'ine dayanarak
kullanıcının sorusunu cevapla.

Cevabı mümkün olduğunca kısa tut.
"""


    log.info(
        "Gemini API'ye istek gönderiliyor: %s",
        get_gemini_model(),
    )

    response = _generate_content(client, prompt)

    answer = (
        getattr(response, "text", None)
        or ""
    ).strip()

    if not answer:
        raise RuntimeError(
            "Gemini boş cevap döndürdü."
        )

    log.info(
        "LLM cevabı başarıyla alındı."
    )

    return answer