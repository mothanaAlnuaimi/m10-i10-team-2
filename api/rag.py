import re
import time
import json
import logging
from typing import Tuple
import concurrent.futures

# Configure structured logging to standard output for Docker capture
logger = logging.getLogger("api.rag")
logger.setLevel(logging.INFO)
if not logger.handlers:
    handler = logging.StreamHandler()
    formatter = logging.Formatter('%(message)s')
    handler.setFormatter(formatter)
    logger.addHandler(handler)

PROMPT_TEMPLATE = """\
You are answering a recipe question. Use ONLY the numbered sources below.
Cite each claim with the source number in square brackets, e.g. [1].
If the sources do not contain the answer, say: I cannot answer this from the available sources.

Sources:
{sources}

Question: {question}
Answer:"""

SENTINEL = "I cannot answer this from the available sources"
CITATION_PATTERN = re.compile(r"\[(\d+)\]")


def assemble_prompt(question: str, chunks: list[dict]) -> Tuple[str, dict[int, dict]]:
    numbered: dict[int, dict] = {}
    lines = []
    for i, chunk in enumerate(chunks, start=1):
        numbered[i] = chunk
        lines.append(f"[{i}] {chunk['text']}")
    sources = "\n".join(lines)
    return PROMPT_TEMPLATE.format(sources=sources, question=question), numbered


def extract_citations(answer: str, numbered: dict[int, dict]) -> list[dict]:
    cited: list[dict] = []
    seen: set[int] = set()
    for match in CITATION_PATTERN.finditer(answer):
        idx = int(match.group(1))
        if idx in numbered and idx not in seen:
            seen.add(idx)
            chunk = numbered[idx]
            cited.append({"chunk_id": chunk["chunk_id"], "score": chunk["score"]})
    return cited


def compose_rag(question: str, embedder, weaviate_client, generator, k: int = 4) -> dict:
    start_time = time.time()
    
    # 1. Retrieval Phase
    vector = embedder.encode(question).tolist()
    raw_query = (
        weaviate_client.query.get("Chunk", ["chunk_id", "text"])
        .with_near_vector({"vector": vector})
        .with_limit(k)
        .with_additional(["distance"])
        .do()
    )
    retrieved = [
        {
            "chunk_id": c["chunk_id"],
            "text": c["text"],
            "score": 1.0 - c["_additional"]["distance"],
        }
    )
    
    # 2. Generator Phase with Timeout and Fallback
    if not retrieved:
        log_payload = {
            "timestamp": time.time(),
            "level": "INFO",
            "question": question,
            "latency_seconds": time.time() - start_time,
            "status": "empty_retrieval",
            "chunks_retrieved": 0
        }
        logger.info(json.dumps(log_payload))
        return {"answer": SENTINEL, "citations": [], "confidence": 0.0}

    prompt, numbered = assemble_prompt(question, retrieved)
    
    # Enforce per-call timeout on the generative pipeline
    try:
        with concurrent.futures.ThreadPoolExecutor() as executor:
            future = executor.submit(generator, prompt, max_new_tokens=256, do_sample=False)
            outputs = future.result(timeout=10.0)  # 10 second timeout ceiling
            raw = outputs[0]["generated_text"]
    except concurrent.futures.TimeoutError:
        log_payload = {
            "timestamp": time.time(),
            "level": "ERROR",
            "question": question,
            "latency_seconds": time.time() - start_time,
            "status": "generation_timeout",
            "chunks_retrieved": len(retrieved)
        }
        logger.info(json.dumps(log_payload))
        return {"answer": SENTINEL, "citations": [], "confidence": 0.0}
    except Exception as exc:
        log_payload = {
            "timestamp": time.time(),
            "level": "ERROR",
            "question": question,
            "latency_seconds": time.time() - start_time,
            "status": f"generation_failure: {str(exc)}",
            "chunks_retrieved": len(retrieved)
        }
        logger.info(json.dumps(log_payload))
        return {"answer": SENTINEL, "citations": [], "confidence": 0.0}

    # 3. Citation and Grounding Contract Validation
    citations = extract_citations(raw, numbered)
    if not citations:
        log_payload = {
            "timestamp": time.time(),
            "level": "WARN",
            "question": question,
            "latency_seconds": time.time() - start_time,
            "status": "grounding_refusal_no_citations",
            "chunks_retrieved": len(retrieved)
        }
        logger.info(json.dumps(log_payload))
        return {"answer": SENTINEL, "citations": [], "confidence": 0.0}

    confidence = sum(c["score"] for c in citations) / len(citations)
    confidence = max(0.0, min(1.0, confidence))
    
    # 4. Final Structured Output and Success Logging
    log_payload = {
        "timestamp": time.time(),
        "level": "INFO",
        "question": question,
        "latency_seconds": time.time() - start_time,
        "status": "success",
        "chunks_retrieved": len(retrieved),
        "citations_resolved": len(citations),
        "confidence_score": confidence
    }
    logger.info(json.dumps(log_payload))
    
    return {"answer": raw, "citations": citations, "confidence": confidence}