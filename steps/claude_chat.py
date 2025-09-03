import json
import os
from typing import List, Dict
import boto3
import dotenv
dotenv.load_dotenv()

_bedrock = boto3.client('bedrock-runtime')
_CLAUDE_MODEL_ID = os.getenv('BEDROCK_CLAUDE_MODEL', 'anthropic.claude-3-5-sonnet-20240620-v1:0')
print(f"[chat] module loaded (model={_CLAUDE_MODEL_ID})")

async def chat_claude(messages: List[Dict[str, str]]) -> str:
    """Minimal Claude chat: messages = [{role: 'user'|'assistant', content: '...'}]"""
    # Convert to Bedrock messages format
    bedrock_messages = []
    for m in messages[-20:]:  # keep last 20 to limit token use
        role = m.get('role')
        content = m.get('content', '')
        if role not in ('user', 'assistant'):
            continue
        bedrock_messages.append({"role": role, "content": content})

    resp = _bedrock.invoke_model(
        modelId=_CLAUDE_MODEL_ID,
        body=json.dumps({
            "anthropic_version": "bedrock-2023-05-31",
            "messages": bedrock_messages,
            "max_tokens": 1000,
            "temperature": 0.2
        })
    )
    data = json.loads(resp['body'].read())
    text = ""
    if isinstance(data, dict):
        parts = data.get('content') or []
        for p in parts:
            if isinstance(p, dict) and p.get('type') == 'text':
                text += p.get('text', '')
    return text.strip()
