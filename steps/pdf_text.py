import io
from typing import Awaitable
import dotenv
dotenv.load_dotenv()

import PyPDF2
print("[pdf_text] module loaded (PyPDF2)")

async def extract_pdf_text(content: bytes) -> str:
    print(f"[pdf_text] extracting from {len(content)} bytes")
    reader = PyPDF2.PdfReader(io.BytesIO(content))
    text = ""
    for page in reader.pages:
        page_text = page.extract_text() or ""
        text += page_text + "\n"
    return text
