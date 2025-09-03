from typing import List
import dotenv
dotenv.load_dotenv()

async def chunk_text(text: str, max_chars: int = 1000, overlap: int = 100) -> List[str]:
    print(f"[chunk] len(text)={len(text)}, max_chars={max_chars}, overlap={overlap}")
    chunks = []
    start = 0
    n = len(text)
    while start < n:
        end = min(n, start + max_chars)
        chunk = text[start:end]
        chunks.append(" ".join(chunk.split()))
        if end == n:
            break
        start = end - overlap if overlap > 0 else end
        if start < 0:
            start = 0
    print(f"[chunk] created {len(chunks)} chunks")
    # Print any 2 chunks
    for i, c in enumerate(chunks[:2]):
        print(f"[chunk] chunk {i}: {c}")
    return [c for c in chunks if c]
