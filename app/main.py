from fastapi import FastAPI
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.routers import auth, transactions, users, wallets

app = FastAPI(
    title=settings.APP_NAME,
    description="Virtual wallet simulation API with role-based access control",
    version="0.1.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
)

# Register routers
app.include_router(auth.router, prefix="/api")
app.include_router(users.router, prefix="/api")
app.include_router(wallets.router, prefix="/api")
app.include_router(transactions.router, prefix="/api")


@app.get("/")
async def root() -> dict[str, str]:
    """Root endpoint."""
    return {"message": "FastAPI Wallet API", "docs": "/api/docs"}


@app.get("/health")
async def health_check() -> JSONResponse:
    """Health check endpoint for monitoring."""
    return JSONResponse(
        status_code=200,
        content={"status": "healthy", "service": "fastapi-wallet"},
    )
