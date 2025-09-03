import json
from typing import List, Dict, Any
from .embed import bedrock_embed
from .opensearch_index import search_knn
import boto3
import os
import asyncio
import dotenv
dotenv.load_dotenv()

_bedrock = boto3.client('bedrock-runtime')
_CLAUDE_MODEL_ID = os.getenv('BEDROCK_CLAUDE_MODEL', 'anthropic.claude-3-haiku-20240307-v1:0')

async def rag_chat_once(message: str, k: int = 5) -> Dict[str, Any]:
    # 1) retrieve
    qvec = await bedrock_embed(message)
    hits = await search_knn(qvec, size=k)
    context_blocks = []
    sources: List[Dict[str, Any]] = []
    for h in hits:
        src = {
            "doc_id": h.get("doc_id"),
            "chunk_index": h.get("chunk_index"),
        }
        sources.append(src)
        context_blocks.append(
            f"[doc_id={src['doc_id']} chunk={src['chunk_index']}]\n{h.get('text','')}"
        )
    context = "\n\n".join(context_blocks) if context_blocks else "(no context)"

    # 2) ask Claude to answer only from context and return strict JSON
    system = (
        "You are a retrieval QA assistant. Answer ONLY using the provided context. "
        "If the answer is not fully supported, say you don't know. "
        "Return strictly a JSON object with keys: answer (string), grounded (boolean), citations (array of {doc_id, chunk_index})."
    )
    user = (
        f"Question: {message}\n\nContext:\n{context}\n\n"
        "Return JSON like: {\"answer\":\"...\",\"grounded\":true,\"citations\":[{\"doc_id\":\"...\",\"chunk_index\":0}]}"
    )
    # Retry logic for throttling
    for attempt in range(3):
        try:
            resp = _bedrock.invoke_model(
                modelId=_CLAUDE_MODEL_ID,
                body=json.dumps({
                    "anthropic_version": "bedrock-2023-05-31",
                    "system": system,
                    "messages": [
                        {"role": "user", "content": [{"type": "text", "text": user}]}
                    ],
                    "max_tokens": 800,
                    "temperature": 0.2
                })
            )
            break
        except Exception as e:
            if "ThrottlingException" in str(e) and attempt < 2:
                await asyncio.sleep(2 ** attempt)  # 1s, 2s, 4s
                continue
            raise
    data = json.loads(resp['body'].read())
    text = ""
    for p in data.get('content') or []:
        if isinstance(p, dict) and p.get('type') == 'text':
            text += p.get('text', '')
    # Try parse JSON
    start = text.find('{')
    end = text.rfind('}') + 1
    result: Dict[str, Any] = {"answer": text.strip(), "grounded": False, "citations": sources}
    if start != -1 and end > 0:
        try:
            parsed = json.loads(text[start:end])
            if isinstance(parsed, dict):
                # fill defaults
                result["answer"] = parsed.get("answer", "").strip() or result["answer"]
                result["grounded"] = bool(parsed.get("grounded", False))
                parsed_cites = parsed.get("citations")
                if isinstance(parsed_cites, list):
                    result["citations"] = parsed_cites
        except Exception:
            pass
    return result
