import boto3
import json
from typing import List, Dict
from services.aws_document_service import AWSDocumentService

class AWSFlashcardService:
    def __init__(self):
        self.doc_service = AWSDocumentService()
        self.bedrock = boto3.client('bedrock-runtime')

    async def generate_flashcards(self, topic: str, count: int = 5) -> List[Dict[str, str]]:
        # Retrieve relevant chunks
        relevant_chunks = self.doc_service.search_similar_chunks(topic, n_results=5)
        
        if not relevant_chunks:
            raise Exception("No relevant content found for the topic")
        
        context = "\n\n".join(relevant_chunks)
        
        prompt = f"""Based on the following content, create {count} flashcards about {topic}.

Content:
{context}

Generate flashcards in JSON format:
[
  {{"question": "Question text", "answer": "Answer text"}},
  ...
]

Make questions clear and answers concise. Focus on key concepts and facts."""

        response = self.bedrock.invoke_model(
            modelId='anthropic.claude-v2',
            body=json.dumps({
                "prompt": f"\n\nHuman: {prompt}\n\nAssistant:",
                "max_tokens_to_sample": 1500,
                "temperature": 0.7
            })
        )
        
        result = json.loads(response['body'].read())
        flashcards_text = result['completion']
        
        try:
            # Extract JSON from response
            start = flashcards_text.find('[')
            end = flashcards_text.rfind(']') + 1
            json_str = flashcards_text[start:end]
            flashcards = json.loads(json_str)
            return flashcards[:count]
        except (json.JSONDecodeError, ValueError):
            raise Exception("Failed to parse flashcards from LLM response")