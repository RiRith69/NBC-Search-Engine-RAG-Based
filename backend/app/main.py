from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api.routes import router
from .core.config import Settings
from .services.retrieval import RetrievalService


@asynccontextmanager
async def lifespan(api: FastAPI) -> AsyncIterator[None]:
    api.state.retrieval.warmup()
    yield


def create_app(settings: Settings | None = None) -> FastAPI:
    config = settings or Settings()
    api = FastAPI(
        title="NBC Search Engine",
        version="1.0.0",
        description="English NBC document search with optional cited Gemini answers.",
        lifespan=lifespan,
    )
    api.state.retrieval = RetrievalService(config)
    api.add_middleware(
        CORSMiddleware,
        allow_origins=config.origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )
    api.include_router(router)
    return api


app = create_app()
