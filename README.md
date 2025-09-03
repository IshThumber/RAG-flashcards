# RAG Flashcard Generator - AWS Backend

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
npm install -g serverless
```

2. Configure AWS credentials:
```bash
aws configure
```

3. Deploy to AWS:
```bash
serverless deploy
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
```