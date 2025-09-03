import os
from typing import List, Dict

from opensearchpy import OpenSearch, RequestsHttpConnection
from aws_requests_auth.aws_auth import AWSRequestsAuth
import boto3
import dotenv
dotenv.load_dotenv()

_INDEX = os.getenv('OPENSEARCH_INDEX', 'flashcards')
_EMBED_DIM = int(os.getenv('EMBEDDING_DIM', '1024'))  # adjust if your model differs
print(f"[opensearch] module loaded (index={_INDEX}, dim={_EMBED_DIM})")

def _get_client() -> OpenSearch:
    region = os.getenv('AWS_REGION', 'us-east-1')
    service = 'es'
    credentials = boto3.Session().get_credentials()
    host_env = os.getenv('OPENSEARCH_ENDPOINT', '')
    if not host_env:
        raise RuntimeError('OPENSEARCH_ENDPOINT env var not set')
    host = host_env.replace('https://', '').replace('http://', '')
    awsauth = AWSRequestsAuth(
        aws_access_key=credentials.access_key,
        aws_secret_access_key=credentials.secret_key,
        aws_token=credentials.token,
        aws_host=host,
        aws_region=region,
        aws_service=service,
    )
    return OpenSearch(
        hosts=[{'host': host, 'port': 443}],
        http_auth=awsauth,
        use_ssl=True,
        verify_certs=True,
        connection_class=RequestsHttpConnection,
    )

def _is_mapping_compatible(_os: OpenSearch) -> bool:
    try:
        m = _os.indices.get_mapping(index=_INDEX)
        props = m[_INDEX]['mappings']['properties']
        v = props.get('embedding')
        if not v:
            return False
        if v.get('type') != 'knn_vector':
            return False
        if int(v.get('dimension', 0)) != _EMBED_DIM:
            return False
        return True
    except Exception:
        return False


async def ensure_index():
    _os = _get_client()
    print(f"[opensearch] ensure_index on '{_INDEX}'")
    
    if _os.indices.exists(index=_INDEX):
        print("[opensearch] index exists, checking mapping...")
        if _is_mapping_compatible(_os):
            print("[opensearch] mapping compatible")
            return
        else:
            print("[opensearch] incompatible mapping, deleting and recreating...")
            _os.indices.delete(index=_INDEX)
    
    # mapping = {
    #     "settings": {
    #         "index.knn": True,
    #         "number_of_shards": 1,
    #         "number_of_replicas": 0
    #     },
    #     "mappings": {
    #         "properties": {
    #             "text": {"type": "text"},
    #             "doc_id": {"type": "keyword"},
    #             "chunk_index": {"type": "integer"},
    #             "vector": {
    #                 "type": "knn_vector",
    #                 "dimension": _EMBED_DIM,
    #                 "method": {
    #                     "name": "hnsw",
    #                     "engine": "nmslib",       # required
    #                     "space_type": "cosinesimil"
    #                 }
    #             }
    #         }
    #     }
    # }

    mapping = {
        "settings": {
            "index": {
                "knn": True,
                "number_of_shards": 1,
                "number_of_replicas": 2
            }
        },
        "mappings": {
            "properties": {
                "text": {"type": "text"},
                "doc_id": {"type": "keyword"},
                "chunk_index": {"type": "integer"},
                "embedding": {
                    "type": "knn_vector",
                    "dimension": _EMBED_DIM,   # Titan V2 embedding dim
                    "method": {
                        "name": "hnsw",
                        "space_type": "cosinesimil"
                    }
                },
                "source": {"type": "keyword"}
            }
        }   
    }

    _os.indices.create(index=_INDEX, body=mapping)
    print("[opensearch] index created with knn_vector mapping")

# async def index_chunks(doc_id: str, chunks: List[str], vectors: List[List[float]]):
#     _os = _get_client()
#     for i, (text, vec) in enumerate(zip(chunks, vectors)):
#         print(f"[opensearch] index doc {doc_id}_{i}")
#         _os.index(index=_INDEX, id=f"{doc_id}_{i}", body={
#             'text': text,
#             'doc_id': doc_id,
#             'chunk_index': i,
#             'vector': vec,
#         })


async def index_chunks(doc_id: str, chunks: List[str], vectors: List[List[float]]):
    _os = _get_client()
    for i, (text, vec) in enumerate(zip(chunks, vectors)):
        assert len(vec) == 1024, f"Vector length {len(vec)} != 1024"
        print(f"[opensearch] index doc {doc_id}_{i}")
        _os.index(
            index=_INDEX,
            id=f"{doc_id}_{i}",
            body={
                "text": text,
                "doc_id": doc_id,
                "chunk_index": i,
                "embedding": vec,
            }
        )
    
    # Print the number of indexed documents
    print(f"[opensearch] indexed {len(chunks)} documents")
    # Print any 2 chunks
    for i, c in enumerate(chunks[:2]):
        print(f"[opensearch] chunk {i}: {c}")
    
    # Optional: make chunks immediately searchable
    _os.indices.refresh(index=_INDEX)
    print(f"[opensearch] index refreshed")


async def search_knn(query_vec: List[float], size: int = 5) -> List[Dict]:
    print(f"[opensearch] search_knn size={size}")
    [print(f"query_vector={query_vec}") if query_vec else None]
    body = {
        "size": size,
        "query": {
            "knn": {"embedding": {"vector": query_vec, "k": size}}
        }
    }
    _os = _get_client()
    try:
        res = _os.search(index=_INDEX, body=body)
    except Exception as e:
        msg = str(e)
        if 'is not knn_vector type' in msg:
            raise RuntimeError("OpenSearch index mapping for field 'embedding' is not knn_vector. Reset the index to apply the correct mapping.")
        raise
    return [hit['_source'] for hit in res['hits']['hits']]

async def get_index_status() -> Dict:
    """Return a status dict for UI: configured, reachable, index_exists, error."""
    try:
        _os = _get_client()
    except Exception as e:
        return {"configured": False, "reachable": False, "index_exists": False, "error": str(e)}
    try:
        reachable = bool(_os.ping())
        exists = False
        err = None
        if reachable:
            try:
                exists = bool(_os.indices.exists(index=_INDEX))
            except Exception as e:
                err = str(e)
        return {"configured": True, "reachable": reachable, "index_exists": exists, "error": err}
    except Exception as e:
        return {"configured": True, "reachable": False, "index_exists": False, "error": str(e)}


async def reset_index():
    """Drop and recreate the index with the correct mapping."""
    _os = _get_client()
    if _os.indices.exists(index=_INDEX):
        print(f"[opensearch] deleting index '{_INDEX}'")
        _os.indices.delete(index=_INDEX)
    await ensure_index()
