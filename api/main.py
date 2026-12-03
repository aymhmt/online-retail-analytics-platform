import os
import logging
import time
import uuid
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles

PROJECT_ROOT = Path(__file__).resolve().parent.parent
WEB_ROOT = PROJECT_ROOT / "dashboard" / "web"
TEMPLATE_ROOT = PROJECT_ROOT / "api" / "templates"
RETAIL_VERSION = os.getenv("RETAIL_VERSION", str(int(time.time())))
load_dotenv(PROJECT_ROOT / ".env")

from api.routes.ai import router as ai_router
from api.routes.retail_analytics import router as retail_analytics_router
from api.routes.retail_governance import router as retail_governance_router
from api.routes.retail_ml import router as ml_router
from api.services.warehouse import get_table_counts
from api.services.platform_logs import record_request_log

app = FastAPI(
	title="RetailLens",
	description="UCI Online Retail verisi için satış, ürün ve müşteri aktivite analitiği.",
	version="1.0.0",
)
templates = Jinja2Templates(directory=str(TEMPLATE_ROOT))
PAGE_DEFINITIONS = {
	"overview": {
		"title": "Yönetici Özeti",
		"subtitle": "Satış, ürün ve müşteri içgörüleri · tarihsel veri",
		"path": "/",
		"label": "Genel Bakış",
		"group": None,
	},
	"sales": {
		"title": "Satış ve İade Analizi",
		"subtitle": "Fatura, net satış ve iade eğilimleri (GBP)",
		"path": "/sales",
		"label": "Satış & İadeler",
		"group": "BUSINESS",
	},
	"customers": {
		"title": "Müşteri Analizi",
		"subtitle": "Pseudonim müşteri kimlikleri ve satın alma davranışı",
		"path": "/customers",
		"label": "Müşteriler",
		"group": "BUSINESS",
	},
	"products": {
		"title": "Ürün Performansı",
		"subtitle": "Ürün bazında sipariş, adet ve net satış",
		"path": "/products",
		"label": "Ürün Performansı",
		"group": "BUSINESS",
	},
	"activity": {
		"title": "Müşteri Aktivitesi",
		"subtitle": "Gözlem dönemi sonuna göre tarihsel recency sinyali",
		"path": "/activity",
		"label": "Müşteri Aktivitesi",
		"group": "BUSINESS",
	},
	"anomalies": {
		"title": "Aykırı Satışlar",
		"subtitle": "İstatistiksel inceleme gerektirebilecek satış satırları",
		"path": "/anomalies",
		"label": "Aykırı Satışlar",
		"group": "MODELLER",
	},
	"quality": {
		"title": "Veri Kalitesi",
		"subtitle": "Kaynak kayıtları, ilişkiler ve tutar doğrulamaları",
		"path": "/data-quality",
		"label": "Veri Kalitesi",
		"group": "DATA",
	},
	"lineage": {
		"title": "Veri Akış Haritası",
		"subtitle": "UCI kaynağından analitik ambarına dönüşüm adımları",
		"path": "/lineage",
		"label": "Veri Kökeni",
		"group": "DATA",
	},
	"catalog": {
		"title": "Veri Sözlüğü",
		"subtitle": "Perakende veri ambarı tabloları ve alan tanımları",
		"path": "/catalog",
		"label": "Veri Kataloğu",
		"group": "DATA",
	},
	"segments": {
		"title": "Müşteri Segmentleri",
		"subtitle": "Recency, sipariş sıklığı ve parasal değere göre keşifsel kümeler",
		"path": "/segments",
		"label": "Müşteri Segmentleri",
		"group": "MODELLER",
	},
	"forecast": {
		"title": "Satış Tahmini",
		"subtitle": "Aylık satış serisi için geriye dönük testli baz modeller",
		"path": "/forecast",
		"label": "Satış Tahmini",
		"group": "MODELLER",
	},
	"sources": {
		"title": "Veri Kaynağı",
		"subtitle": "Resmî veri kümesi, lisans ve kapsam bilgisi",
		"path": "/data-sources",
		"label": "Veri Kaynağı",
		"group": "DATA",
	},
	"warehouse": {
		"title": "Veri Ambarı",
		"subtitle": "Yıldız şema, kayıt sayıları ve aktarım sürümü",
		"path": "/data-warehouse",
		"label": "Veri Ambarı",
		"group": "DATA",
	},
	"system": {
		"title": "Sistem Sağlığı",
		"subtitle": "API ve veri ambarı bağlantı durumu",
		"path": "/system-health",
		"label": "Sistem Durumu",
		"group": "SYSTEM",
	},
	"logs": {
		"title": "İstek Kayıtları",
		"subtitle": "API istek kimliği, yanıt durumu ve servis süresi",
		"path": "/logs",
		"label": "İstek Kayıtları",
		"group": "SYSTEM",
	},
	"analyst": {
		"title": "Veri Analisti",
		"subtitle": "Perakende satış verisine ve dokümanlara soru sorun",
		"path": "/analyst",
		"label": "AI Analist",
		"group": None,
	},
}

allowed_origins = [
	origin.strip()
	for origin in os.getenv(
		"RETAIL_CORS_ORIGINS",
		"http://localhost:5173,http://127.0.0.1:5173",
	).split(",")
	if origin.strip()
]
app.add_middleware(
	CORSMiddleware,
	allow_origins=allowed_origins,
	allow_methods=["GET", "POST"],
	allow_headers=["*"],
)

app.include_router(retail_analytics_router, prefix="/api")
app.include_router(ai_router, prefix="/api")
app.include_router(ml_router, prefix="/api")
app.include_router(retail_governance_router, prefix="/api")
app.mount("/assets", StaticFiles(directory=WEB_ROOT), name="assets")

logging.basicConfig(
	level=os.getenv("RETAIL_LOG_LEVEL", "INFO"),
	format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
request_logger = logging.getLogger("retail.request")


@app.middleware("http")
async def request_observability(request: Request, call_next):
	request_id = request.headers.get("x-request-id") or str(uuid.uuid4())
	request.state.request_id = request_id
	started = time.perf_counter()
	path = request.url.path

	try:
		response = await call_next(request)
	except Exception:
		elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
		request_logger.exception("request_failed request_id=%s method=%s path=%s duration_ms=%s", request_id, request.method, path, elapsed_ms)
		raise
	response.headers["X-Request-ID"] = request_id
	response.headers["X-Process-Time-Ms"] = str(round((time.perf_counter() - started) * 1000, 2))
	record_request_log(
		request_id=request_id,
		method=request.method,
		path=path,
		status_code=response.status_code,
		duration_ms=float(response.headers["X-Process-Time-Ms"]),
	)
	request_logger.info("request_complete request_id=%s method=%s path=%s status=%s duration_ms=%s", request_id, request.method, path, response.status_code, response.headers["X-Process-Time-Ms"])
	return response


@app.get("/", tags=["platform"])
def read_root(request: Request):
	return render_page(request, "overview")


@app.get("/health", tags=["platform"])
@app.get("/api/health", tags=["platform"], include_in_schema=True)
def health_check():
	try:
		tables = get_table_counts()
	except OSError:
		return {"status": "degraded", "warehouse": "unavailable", "tables": {}}

	return {"status": "ok", "warehouse": "ready", "tables": tables}


def render_page(request: Request, page: str):
	definition = PAGE_DEFINITIONS[page]
	nav_groups = [
		{
			"key": "business",
			"title": "TİCARİ ANALİZ",
			"items": [PAGE_DEFINITIONS[key] for key in ("sales", "products", "customers")],
		},
		{
			"key": "models",
			"title": "MODELLER",
			"items": [PAGE_DEFINITIONS[key] for key in ("segments", "forecast", "anomalies")],
		},
		{
			"key": "data",
			"title": "VERİ",
			"items": [PAGE_DEFINITIONS[key] for key in ("quality", "sources", "warehouse")],
		},
	]
	return templates.TemplateResponse(
		request=request,
		name="retail.html",
		context={
			"page": page,
			"page_title": definition["title"],
			"page_subtitle": definition["subtitle"],
			"nav_groups": nav_groups,
			"overview_item": PAGE_DEFINITIONS["overview"],
			"app_version": RETAIL_VERSION,
		},
	)


@app.get("/{page}", include_in_schema=False)
def read_dashboard_page(page: str, request: Request):
	page_key = next(
		(
			key
			for key, definition in PAGE_DEFINITIONS.items()
			if definition["path"].strip("/") == page
		),
		None,
	)
	if page_key is None or page_key == "overview":
		raise HTTPException(status_code=404, detail="Sayfa bulunamadı.")
	return render_page(request, page_key)
