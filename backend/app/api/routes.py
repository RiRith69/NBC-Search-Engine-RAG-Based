import psycopg
from fastapi import APIRouter, HTTPException, Request

from ..database.connection import Unavailable
from ..schemas import Health, SearchRequest, SearchResponse
from ..services.chat import handle_query

router = APIRouter(prefix="/api/v1")


@router.get("/health")
def health(request: Request) -> Health:
    return request.app.state.retrieval.health()


@router.post("/search", response_model_exclude_none=True)
def search(body: SearchRequest, request: Request) -> SearchResponse:
    try:
        return handle_query(body, request.app.state.retrieval)
    except (Unavailable, psycopg.Error):
        raise HTTPException(
            503, "Search is unavailable. Check the selected collection and connection."
        ) from None
    except Exception:
        raise HTTPException(
            502, "The retrieval service could not return valid passages."
        ) from None
