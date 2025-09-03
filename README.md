# RAG Flashcard Generator

This project is a Retrieval-Augmented Generation (RAG) system for creating and managing flashcards from documents, leveraging AWS services and generative AI. Users can upload PDFs, extract text, generate flashcards using LLMs, and store/retrieve data efficiently. The backend is modular and integrates with S3, Textract, Bedrock (Titan embeddings & Claude LLM), OpenSearch, Lambda, and API Gateway. A web interface is provided for easy interaction with study materials.

## AWS Services Used

- **S3**: Document storage
- **Textract**: PDF text extraction
- **Bedrock**: Embeddings (Titan) + LLM (Claude)
- **OpenSearch**: Vector database
- **Lambda**: Serverless API
- **API Gateway**: REST endpoints

## Setup

1. Install dependencies:

```bash
pip install -r requirements.txt
```

## Local Development

```bash
python run.py
```

## API Endpoints

- `POST /upload` - Upload PDF to S3 + process with Textract
- `POST /generate` - Generate flashcards using Bedrock RAG
- `GET /health` - Health check

## Environment Variables

```
AWS_REGION=us-east-1
S3_BUCKET=rag-flashcards-docs
OPENSEARCH_ENDPOINT=https://your-domain.us-east-1.es.amazonaws.com
AWS_ACCESS_KEY_ID=<access-key>
AWS_SECRET_ACCESS_KEY=<secret-key>
OPENSEARCH_INDEX=flashcards
EMBEDDING_DIM=1024
BEDROCK_EMBED_MODEL=amazon.titan-embed-text-v2:0
BEDROCK_CLAUDE_MODEL=anthropic.claude-3-5-sonnet-20240620-v1:0
```
