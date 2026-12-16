from fastapi import FastAPI

from app.core.health import router as health_router
from app.core.lifespan import lifespan
from app.modules.auth_rbac.router import router as auth_rbac_router

app = FastAPI(title="Agentic HRMS API", version="0.1.0", lifespan=lifespan)
app.include_router(health_router)
app.include_router(auth_rbac_router)


@app.get("/health", tags=["health"])
async def health() -> dict[str, str]:
    return {"status": "ok"}
