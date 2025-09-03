import json
import os
import boto3
from typing import List
import dotenv
dotenv.load_dotenv()

_bedrock = boto3.client('bedrock-runtime')
_EMBED_MODEL_ID = os.getenv('BEDROCK_EMBED_MODEL', 'amazon.titan-embed-text-v1')
print(f"[embed] module loaded (model={_EMBED_MODEL_ID})")

async def bedrock_embed(text: str) -> List[float]:
    print(f"[embed] embedding text len={len(text)}")
    resp = _bedrock.invoke_model(
        modelId=_EMBED_MODEL_ID,
        body=json.dumps({"inputText": text})
    )
    result = json.loads(resp['body'].read())
    print(f"[embed] embedding result keys: {list(result.keys())}")
    # Print any 2 embeddings
    for i, emb in enumerate(result['embedding'][:2]):
        print(f"[embed] embedding {i}: {emb}")
    return result['embedding']
