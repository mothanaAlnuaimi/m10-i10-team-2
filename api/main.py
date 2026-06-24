import os
import asyncio
import concurrent.futures
from contextlib import asynccontextmanager

import spacy
import weaviate
from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from neo4j import GraphDatabase
from sentence_transformers import SentenceTransformer

from .deps import get_embedder, get_generator, get_nlp, get_session, get_weaviate
from .kg import wrap_kg_query
from .m8_rag import load_generator
from .models import (
    ExtractRequest,
    ExtractResponse,
    HealthResponse,
    KGRequest,
    KGResponse,
    RAGRequest,
    RAGResponse,
    UnsupportedQueryDetail,
)
from .nlp import extract_entities
from .rag import compose_rag
from .w9b_mapper.errors import UnsupportedQueryError
from .w9b_mapper.shapes import SUPPORTED_PATTERNS
from .settings import Settings

settings = Settings()

@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.neo4j_driver = GraphDatabase.driver(
        settings.neo4j_uri,
        auth=(settings.neo4j_user, settings.neo4j_password),
    )
    app.state.weaviate_client = weaviate.Client(settings.weaviate_url)
    app.state.nlp = spacy.load("en_core_web_sm")
    app.state.generator = load_generator()
    app.state.embedder = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
    yield
    app.state.neo4j_driver.close()


app = FastAPI(title="M10 Recipe Service", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.web_origin],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.post("/extract", response_model=ExtractResponse)
def extract(req: ExtractRequest, nlp=Depends(get_nlp)) -> ExtractResponse:
    try:
        return ExtractResponse(entities=extract_entities(req.text, nlp))
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Extraction failure: {str(exc)}"
        )


@app.post("/kg/query", response_model=KGResponse)
def kg_query(req: KGRequest, session=Depends(get_session)) -> KGResponse:
    try:
        cypher, params = wrap_kg_query(req.question)
    except UnsupportedQueryError:
        raise HTTPException(
            status_code=422,
            detail=UnsupportedQueryDetail(
                reason="unsupported_question",
                supported_patterns=list(SUPPORTED_PATTERNS),
            ).model_dump(),
        )
    
    try:
        rows = [r.data() for r in session.run(cypher, **params)]
        return KGResponse(cypher=cypher, rows=rows, count=len(rows))
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"KG Query execution failure: {str(exc)}"
        )


@app.post("/rag/answer", response_model=RAGResponse)
def rag_answer(
    req: RAGRequest,
    weaviate_client=Depends(get_weaviate),
    generator=Depends(get_generator),
    embedder=Depends(get_embedder),
) -> RAGResponse:
    try:
        result = compose_rag(req.question, embedder, weaviate_client, generator, k=req.k)
        return RAGResponse(**result)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"RAG formulation failure: {str(exc)}"
        )


@app.get("/healthz", response_model=HealthResponse)
def healthz() -> HealthResponse:
    return HealthResponse(status="ok")


@app.get("/readyz")
def readyz(
    session=Depends(get_session),
    weaviate_client=Depends(get_weaviate),
):
    detail = {"neo4j": "unknown", "weaviate": "unknown"}
    
    def probe_databases():
        session.run("RETURN 1").single()
        detail["neo4j"] = "ok"
        
        if weaviate_client.is_ready():
            detail["weaviate"] = "ok"
        else:
            detail["weaviate"] = "not ready"

    try:
        with concurrent.futures.ThreadPoolExecutor() as executor:
            future = executor.submit(probe_databases)
            future.result(timeout=2.0)
            
    except concurrent.futures.TimeoutError:
        raise HTTPException(
            status_code=503, 
            detail={"error": "Readiness probe timed out within 2 seconds", "current_state": detail}
        )
    except Exception as exc:
        if detail["neo4j"] != "ok" and "neo4j" in str(exc).lower():
            detail["neo4j"] = f"unavailable: {exc.__class__.__name__}"
        if detail["weaviate"] != "ok" and "weaviate" in str(exc).lower():
            detail["weaviate"] = f"unavailable: {exc.__class__.__name__}"

    if detail["neo4j"] != "ok" or detail["weaviate"] != "ok":
        raise HTTPException(status_code=503, detail=detail)
        
    return detail