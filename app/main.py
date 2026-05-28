from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import logging
from dotenv import load_dotenv
from ..config import settings
from ..auth import security  # noqa: F401 (import affects global JWT)
from .routers import health, auth, sales_orders, invoices, promos

load_dotenv()
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Orange Sales")

# CORS — allow all Pomegranate frontends
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:4021", "http://127.0.0.1:4021"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(health.router, tags=["health"])
app.include_router(auth.router, prefix="/auth", tags=["auth"])
app.include_router(sales_orders.router, prefix="/sales-orders", tags=["sales_orders"])
app.include_router(invoices.router, prefix="/invoices", tags=["invoices"])
app.include_router(promos.router, prefix="/promos", tags=["promos"])

# Startup: run migrations (Salak pattern)
@app.on_event("startup")
def startup():
    logger.info("Running migrations...")
    try:
        from migrate import run_migrations
        run_migrations()
        logger.info("Migrations done.")
    except Exception as e:
        logger.error(f"Migration failed: {e}")
