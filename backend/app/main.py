from fastapi import FastAPI

from app.core.lifespan import lifespan

app = FastAPI(title="Agentic HRMS API", version="0.1.0", lifespan=lifespan)


@app.get("/health", tags=["health"])
async def health() -> dict[str, str]:
    return {"status": "ok"}
