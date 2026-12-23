"""
FastAPI main application for ARGUS.
Sets up the API with database, monitoring, logging, and routers.
"""
import logging
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from prometheus_fastapi_instrumentator import Instrumentator

from argus.db.database import create_db_and_tables
from argus.config import settings
from argus.api.routers import registry, monitoring, audit, qa, model_lab


# Configure structured logging
structlog.configure(
    processors=[
        structlog.stdlib.filter_by_level,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.stdlib.PositionalArgumentsFormatter(),
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.processors.UnicodeDecoder(),
        structlog.processors.JSONRenderer(),
    ],
    context_class=dict,
    logger_factory=structlog.stdlib.LoggerFactory(),
    cache_logger_on_first_use=True,
)

# Set up standard logging
logging.basicConfig(
    format="%(message)s",
    level=settings.log_level,
)

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan context manager.
    Handles startup and shutdown events.
    """
    # Startup
    logger.info("ARGUS Starting up...")
    try:
        await create_db_and_tables()
        logger.info("Database tables created/verified")
    except Exception as e:
        logger.error(f"Failed to initialize database: {e}")
        # Non-fatal - continue startup

    yield

    # Shutdown
    logger.info("ARGUS Shutting down...")


# Create FastAPI application
app = FastAPI(
    title="Axiom — Explainable AI Governance & Risk Platform",
    description="Unified platform for AI system inventory, EU AI Act risk classification, explainable ML evaluation, fairness/drift monitoring, and cryptographic audit dossiers (ARGUS Engine).",
    version="1.0.0",
    lifespan=lifespan,
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173", "*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Add Prometheus monitoring
Instrumentator().instrument(app).expose(app)

app.include_router(registry.router, prefix="/api/v1/registry", tags=["Registry"])
app.include_router(monitoring.router, prefix="/api/v1/monitoring", tags=["Monitoring"])
app.include_router(audit.router, prefix="/api/v1/audit", tags=["Audit"])
app.include_router(qa.router, prefix="/api/v1/qa", tags=["Q&A"])
app.include_router(model_lab.router, prefix="/api/v1/model-lab", tags=["Model Lab"])


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "brand": "Axiom",
        "engine": "ARGUS",
        "environment": settings.environment,
        "version": "1.0.0",
    }


@app.get("/api/v1/platform/status")
async def platform_status():
    """Live runtime telemetry: database mode, RAG indexed chunks, LLM mode, and loaded ML domains."""
    from sqlalchemy import text
    from argus.db.database import engine, initialize_database
    from argus.core.ml_engines import DOMAIN_SPECS

    initialize_database()
    db_backend = "unknown"
    eu_chunks = 0
    try:
        async with engine.connect() as conn:
            db_backend = engine.url.drivername
            if "postgresql" in db_backend:
                res = await conn.execute(
                    text(
                        "SELECT count(e.id) FROM langchain_pg_embedding e "
                        "JOIN langchain_pg_collection c ON c.uuid = e.collection_id "
                        "WHERE c.name = 'regulations_eu_ai_act'"
                    )
                )
                eu_chunks = int(res.scalar() or 0)
    except Exception:
        pass

    has_gemini = bool(settings.gemini_api_key.get_secret_value())
    has_anthropic = bool(settings.anthropic_api_key.get_secret_value())
    selected_provider = settings.llm_provider or ("anthropic" if has_anthropic else "gemini" if has_gemini else "none")
    active_model = (
        settings.claude_model if selected_provider == "anthropic"
        else settings.gemini_model if selected_provider == "gemini"
        else None
    )

    return {
        "brand": "Axiom",
        "engine": "ARGUS",
        "version": "1.0.0",
        "database": db_backend,
        "rag_corpus": {
            "EU_AI_ACT": eu_chunks,
            "indexed": eu_chunks > 0,
        },
        "llm": {
            "provider": selected_provider if active_model else "none",
            "model": active_model or None,
            "mode": "llm_assisted" if (selected_provider != "none" and active_model) else "local_deterministic_rag",
        },
        "ml_domains": list(DOMAIN_SPECS.keys()),
    }


@app.get("/")
async def root():
    """Root endpoint with API information."""
    return {
        "name": "Axiom",
        "engine": "ARGUS",
        "version": "1.0.0",
        "description": "Explainable AI Governance & Risk Platform",
        "docs": "/docs",
        "health": "/health",
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "argus.api.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.environment == "development",
    )
