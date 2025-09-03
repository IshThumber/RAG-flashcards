import boto3
import uuid
import json
from typing import List
from fastapi import UploadFile
from opensearchpy import OpenSearch, RequestsHttpConnection
from aws_requests_auth.aws_auth import AWSRequestsAuth
import os

class AWSDocumentService:
    def __init__(self):
        self.s3 = boto3.client('s3')
        self.bedrock = boto3.client('bedrock-runtime')
        # Textract removed: we'll extract text locally from the PDF

        # OpenSearch setup
        region = os.getenv('AWS_REGION', 'us-east-1')
        service = 'es'
        credentials = boto3.Session().get_credentials()
        host_env = os.getenv('OPENSEARCH_ENDPOINT', '')
        host = host_env.replace('https://', '').replace('http://', '')
        awsauth = AWSRequestsAuth(
            aws_access_key=credentials.access_key,
            aws_secret_access_key=credentials.secret_key,
            aws_token=credentials.token,
            aws_host=host,
            aws_region=region,
            aws_service=service,
        )

        self.opensearch = OpenSearch(
            hosts=[{'host': host, 'port': 443}],
            http_auth=awsauth,
            use_ssl=True,
            verify_certs=True,
            connection_class=RequestsHttpConnection,
        )

        self.bucket = os.getenv('S3_BUCKET')

    async def process_document(self, file: UploadFile) -> str:
        doc_id = str(uuid.uuid4())
        key = f"documents/{doc_id}.pdf"
        
        # Upload to S3
        content = await file.read()
        self.s3.put_object(Bucket=self.bucket, Key=key, Body=content)
        print(f"Uploaded to S3: Bucket={self.bucket}, Key={key}")
        
        # Extract text locally from the PDF, then embed with Bedrock
        text = self._extract_pdf_text_fallback(content)
        if not text or not text.strip():
            raise ValueError("No extractable text found in PDF. Scanned/image-only PDFs need OCR; Textract is disabled.")
        chunks = self._split_text(text)
        
        # Generate embeddings and store
        for i, chunk in enumerate(chunks):
            embedding = self._get_embedding(chunk)
            
            self.opensearch.index(
                index="flashcards",
                body={
                    "text": chunk,
                    "vector": embedding,
                    "doc_id": doc_id,
                    "chunk_index": i
                },
                id=f"{doc_id}_{i}"
            )
        
        return doc_id

    # Textract helpers removed: using local PDF text extraction only

    def _split_text(self, text: str, chunk_size: int = 1000) -> List[str]:
        words = text.split()
        chunks = []
        current_chunk = []
        current_size = 0
        
        for word in words:
            if current_size + len(word) > chunk_size and current_chunk:
                chunks.append(" ".join(current_chunk))
                current_chunk = [word]
                current_size = len(word)
            else:
                current_chunk.append(word)
                current_size += len(word) + 1
        
        if current_chunk:
            chunks.append(" ".join(current_chunk))
        
        return chunks

    def _get_embedding(self, text: str) -> List[float]:
        response = self.bedrock.invoke_model(
            modelId='amazon.titan-embed-text-v1',
            body=json.dumps({"inputText": text})
        )
        
        result = json.loads(response['body'].read())
        return result['embedding']

    def search_similar_chunks(self, query: str, n_results: int = 5) -> List[str]:
        query_embedding = self._get_embedding(query)
        
        search_body = {
            "size": n_results,
            "query": {
                "knn": {
                    "vector": {
                        "vector": query_embedding,
                        "k": n_results
                    }
                }
            }
        }
        
        response = self.opensearch.search(index="flashcards", body=search_body)
        
        return [hit['_source']['text'] for hit in response['hits']['hits']]

    def _extract_pdf_text_fallback(self, content: bytes) -> str:
        """Fallback PDF text extraction using PyPDF2"""
        import io
        import PyPDF2
        pdf_reader = PyPDF2.PdfReader(io.BytesIO(content))
        text = ""
        for page in pdf_reader.pages:
            text += page.extract_text()
        return text