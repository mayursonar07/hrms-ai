from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.core.config import get_settings
from app.core.database import dispose_engine


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Fail fast on bad settings at startup; release the engine on shutdown."""
    get_settings()
    try:
        yield
    finally:
        await dispose_engine()
