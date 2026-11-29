import os
import logging
import time
import uuid
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles

PROJECT_ROOT = Path(__file__).resolve().parent.parent
WEB_ROOT = PROJECT_ROOT / "dashboard" / "web"
TEMPLATE_ROOT = PROJECT_ROOT / "api" / "templates"
VEGA_VERSION = os.getenv("VEGA_VERSION", str(int(time.time())))
load_dotenv(PROJECT_ROOT / ".env")
load_dotenv(PROJECT_ROOT / ".env.auth")

from api.routes.ai import router as ai_router
from api.routes.analytics import router as analytics_router
from api.routes.ml import router as ml_router
from api.routes.operations import router as operations_router
from api.routes.governance import router as governance_router
from api.routes.auth import router as auth_router
from api.routes.synthetic_sources import router as synthetic_sources_router
from api.services.auth import AuthenticationConfigurationError, auth_enabled, decode_access_token, permission_for_path, role_can_access
from api.services.warehouse import get_table_counts
from api.services.platform_logs import record_request_log

app = FastAPI(
	title="Vega Finans Enterprise Data & AI Intelligence Platform",
	description="Analitik, veri ambarı ve AI analist servisleri.",
	version="1.0.0",
)
templates = Jinja2Templates(directory=str(TEMPLATE_ROOT))
AI_ML_GROUP_TITLE = "AI & ML"

PAGE_DEFINITIONS = {
	"overview": {
		"title": "Genel Bakış",
		"subtitle": "Finansal verilerin birleşik özeti",
		"path": "/",
		"label": "Genel Bakış",
		"group": None,
	},
	"transactions": {
		"title": "Transactions",
		"subtitle": "İşlem hacmi, kanallar ve tür dağılımları",
		"path": "/transactions",
		"label": "Transactions",
		"group": "BUSINESS",
	},
	"expenses": {
		"title": "Expenses",
		"subtitle": "Departman ve kategori bazında harcama görünümü",
		"path": "/expenses",
		"label": "Expenses",
		"group": "BUSINESS",
	},
	"portfolio": {
		"title": "Customer Intelligence",
		"subtitle": "Müşteri profili ve hesap portföyü",
		"path": "/portfolio",
		"label": "Customer Intelligence",
		"group": AI_ML_GROUP_TITLE,
	},
	"activity": {
		"title": "İşlem Kırılımları",
		"subtitle": "İşlem, kanal ve kategori karşılaştırmaları",
		"path": "/activity",
		"label": "İşlem Kırılımları",
		"group": "BUSINESS",
	},
	"records": {
		"title": "Son Kayıtlar",
		"subtitle": "Müşteriyle ilişkilendirilmiş işlem kayıtları",
		"path": "/records",
		"label": "Son Kayıtlar",
		"group": "BUSINESS",
	},
	"anomalies": {
		"title": "İşlem Anomalileri",
		"subtitle": "İşlem tutarlarında sıra dışı örüntüler",
		"path": "/anomalies",
		"label": "İşlem Anomalileri",
		"group": "BUSINESS",
	},
	"quality": {
		"title": "Data Quality",
		"subtitle": "Ambar tabloları için doğruluk, eksiklik ve bütünlük özeti",
		"path": "/data-quality",
		"label": "Data Quality",
		"group": "DATA",
	},
	"etl": {
		"title": "ETL Jobs",
		"subtitle": "Veri yükleme geçmişi, süreler ve kayıt sayaçları",
		"path": "/etl-monitoring",
		"label": "ETL Jobs",
		"group": "SYSTEM",
	},
	"lineage": {
		"title": "Data Lineage",
		"subtitle": "Kaynaklardan analitik çıktılara veri akışı",
		"path": "/lineage",
		"label": "Data Lineage",
		"group": "DATA",
	},
	"catalog": {
		"title": "Data Catalog",
		"subtitle": "Ambar tabloları, kolon tanımları ve veri sözlüğü",
		"path": "/catalog",
		"label": "Data Catalog",
		"group": "DATA",
	},
	"customers": {
		"title": "Customers",
		"subtitle": "Müşteri kayıtlarında arama ve Customer 360 görünümü",
		"path": "/customers",
		"label": "Customers",
		"group": "BUSINESS",
	},
	"segments": {
		"title": "Customer Segmentation",
		"subtitle": "İşlem ve bakiye davranışlarına göre müşteri kümeleri",
		"path": "/segments",
		"label": "Segmentation",
		"group": AI_ML_GROUP_TITLE,
	},
	"churn": {
		"title": "Churn Tahmini",
		"subtitle": "İnaktivite proxy’sine dayalı risk puanları ve açıklayıcı faktörler",
		"path": "/churn",
		"label": "Churn Tahmini",
		"group": "BUSINESS",
	},
	"forecast": {
		"title": "Forecasting",
		"subtitle": "Geçmiş işlem ve gider serilerinden kısa vadeli tahminler",
		"path": "/forecast",
		"label": "Forecasting",
		"group": AI_ML_GROUP_TITLE,
	},
	"data_sources": {
		"title": "Data Sources",
		"subtitle": "Kaynak bağlantılarının yapılandırma durumu",
		"path": "/data-sources",
		"label": "Data Sources",
		"group": "DATA",
	},
	"warehouse": {
		"title": "Data Warehouse",
		"subtitle": "Ambar tabloları, kayıt adetleri ve güncelleme bilgisi",
		"path": "/data-warehouse",
		"label": "Data Warehouse",
		"group": "DATA",
	},
	"accounts": {
		"title": "Accounts",
		"subtitle": "Hesap portföyü, durum ve bakiye bilgileri",
		"path": "/accounts",
		"label": "Accounts",
		"group": "BUSINESS",
	},
	"revenue": {
		"title": "Revenue",
		"subtitle": "Pozitif işlem tutarlarından hesaplanan gelir proxy’si",
		"path": "/revenue",
		"label": "Revenue",
		"group": "BUSINESS",
	},
	"system": {
		"title": "API Health",
		"subtitle": "API, veri ambarı ve entegrasyon durumları",
		"path": "/system-health",
		"label": "API Health",
		"group": "SYSTEM",
	},
	"logs": {
		"title": "Logs",
		"subtitle": "Request ID, API yanıtı ve servis süresi kayıtları",
		"path": "/logs",
		"label": "Logs",
		"group": "SYSTEM",
	},
	"analyst": {
		"title": "AI Analist",
		"subtitle": "Veri ambarı ve şirket dokümanlarına soru sorun",
		"path": "/analyst",
		"label": "AI ANALYST",
		"group": None,
	},
}

allowed_origins = [
	origin.strip()
	for origin in os.getenv(
		"VEGA_CORS_ORIGINS",
		"http://localhost:5173,http://127.0.0.1:5173",
	).split(",")
	if origin.strip()
]
app.add_middleware(
	CORSMiddleware,
	allow_origins=allowed_origins,
	allow_credentials=True,
	allow_methods=["GET", "POST"],
	allow_headers=["*"],
)

app.include_router(analytics_router, prefix="/api")
app.include_router(ai_router, prefix="/api")
app.include_router(ml_router, prefix="/api")
app.include_router(operations_router, prefix="/api")
app.include_router(governance_router, prefix="/api")
app.include_router(auth_router, prefix="/api")
app.include_router(synthetic_sources_router, prefix="/api")
app.mount("/assets", StaticFiles(directory=WEB_ROOT), name="assets")

logging.basicConfig(
	level=os.getenv("VEGA_LOG_LEVEL", "INFO"),
	format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
request_logger = logging.getLogger("finance.request")


@app.middleware("http")
async def request_observability_and_rbac(request: Request, call_next):
	request_id = request.headers.get("x-request-id") or str(uuid.uuid4())
	request.state.request_id = request_id
	started = time.perf_counter()
	path = request.url.path

	if auth_enabled() and path.startswith("/api/") and path != "/api/auth/login":
		authorization = request.headers.get("authorization", "")
		if not authorization.startswith("Bearer "):
			return JSONResponse(
				status_code=401,
				content={"detail": "Bearer token gereklidir.", "request_id": request_id},
				headers={"WWW-Authenticate": "Bearer", "X-Request-ID": request_id},
			)
		try:
			user = decode_access_token(authorization.removeprefix("Bearer ").strip())
		except AuthenticationConfigurationError as error:
			return JSONResponse(status_code=503, content={"detail": str(error), "request_id": request_id})
		except Exception:
			return JSONResponse(
				status_code=401,
				content={"detail": "Bearer token geçersiz veya süresi dolmuş.", "request_id": request_id},
				headers={"WWW-Authenticate": "Bearer", "X-Request-ID": request_id},
			)
		permission = permission_for_path(path)
		if not role_can_access(user["role"], permission):
			return JSONResponse(
				status_code=403,
				content={"detail": "Bu işlem için rolünüz yetkili değil.", "request_id": request_id},
				headers={"X-Request-ID": request_id},
			)
		request.state.user = user

	try:
		response = await call_next(request)
	except Exception:
		elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
		request_logger.exception("request_failed request_id=%s method=%s path=%s duration_ms=%s", request_id, request.method, path, elapsed_ms)
		raise
	response.headers["X-Request-ID"] = request_id
	response.headers["X-Process-Time-Ms"] = str(round((time.perf_counter() - started) * 1000, 2))
	user = getattr(request.state, "user", None)
	record_request_log(
		request_id=request_id,
		method=request.method,
		path=path,
		status_code=response.status_code,
		duration_ms=float(response.headers["X-Process-Time-Ms"]),
		role=user.get("role") if user else None,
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


@app.get("/login", response_class=HTMLResponse, include_in_schema=False)
def read_login():
	return HTMLResponse((TEMPLATE_ROOT / "login.html").read_text(encoding="utf-8"))


def render_page(request: Request, page: str):
	definition = PAGE_DEFINITIONS[page]
	nav_groups = [
		{"title": "DATA", "items": [PAGE_DEFINITIONS[key] for key in ("quality", "lineage", "catalog", "data_sources", "warehouse")]},
		{"title": "BUSINESS", "items": [PAGE_DEFINITIONS[key] for key in ("transactions", "expenses", "activity", "records", "customers", "accounts", "anomalies", "churn", "revenue")]},
		{"title": AI_ML_GROUP_TITLE, "items": [PAGE_DEFINITIONS[key] for key in ("portfolio", "segments", "forecast")]},
		{"title": "SYSTEM", "items": [PAGE_DEFINITIONS[key] for key in ("system", "etl", "logs")]},
	]
	return templates.TemplateResponse(
		request=request,
		name="page.html",
		context={
			"page": page,
			"page_title": definition["title"],
			"page_subtitle": definition["subtitle"],
			"nav_items": list(PAGE_DEFINITIONS.values()),
			"nav_groups": nav_groups,
			"overview_item": PAGE_DEFINITIONS["overview"],
			"analyst_item": PAGE_DEFINITIONS["analyst"],
			"app_version": VEGA_VERSION,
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
