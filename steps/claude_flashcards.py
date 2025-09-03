import json
import os
from typing import List, Dict
import boto3
import dotenv
dotenv.load_dotenv()

_bedrock = boto3.client('bedrock-runtime')
_CLAUDE_MODEL_ID = os.getenv('BEDROCK_CLAUDE_MODEL', 'anthropic.claude-3-5-sonnet-20240620-v1:0')
print(f"[claude] module loaded (model={_CLAUDE_MODEL_ID})")

async def generate_flashcards_from_context(context: str, topic: str, count: int) -> List[Dict[str, str]]:
    print(f"[claude] generating flashcards: topic='{topic}', count={count}, context_len={len(context)}")
    sys_inst = (
        "You are a helpful assistant that creates concise flashcards strictly based on the provided content. "
        "Return only a JSON array with objects {\"question\", \"answer\"}. No prose, no markdown."
    )
    user_text = (
        f"Based on the following content, create {count} flashcards about: {topic}.\n\n"
        f"Content:\n{context}\n\n"
        "Return only a JSON array, e.g.:\n"
        "[{\"question\": \"...\", \"answer\": \"...\"}]"
    )
    resp = _bedrock.invoke_model(
        modelId=_CLAUDE_MODEL_ID,
        body=json.dumps({
            "anthropic_version": "bedrock-2023-05-31",
            "system": sys_inst,
            "messages": [
                {"role": "user", "content": [{"type": "text", "text": user_text}]}
            ],
            "max_tokens": 1200,
            "temperature": 0.3
        })
    )
    data = json.loads(resp['body'].read())
    print("[claude] response received")
    completion = ""
    if isinstance(data, dict):
        for p in data.get('content') or []:
            if isinstance(p, dict) and p.get('type') == 'text':
                completion += p.get('text', '')

    start = completion.find('[')
    end = completion.rfind(']') + 1
    if start == -1 or end <= 0:
        return []
    try:
        arr = json.loads(completion[start:end])
        return arr[:count]
    except Exception:
        return []
