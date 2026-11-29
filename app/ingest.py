import hashlib
import io
from dataclasses import dataclass

from pypdf import PdfReader
from pypdf.errors import PdfReadError

CHUNK_SIZE = 1000
CHUNK_OVERLAP = 200


@dataclass
class Chunk:
    id: str
    doc_id: str
    document: str
    page: int
    text: str


class IngestError(ValueError):
    pass


def split_text(text: str, size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    text = " ".join(text.split())
    if not text:
        return []
    chunks = []
    start = 0
    while True:
        end = min(start + size, len(text))
        if end < len(text):
            # Cut at the last space so words stay whole.
            space = text.rfind(" ", start + size - overlap, end)
            if space > start:
                end = space
        chunks.append(text[start:end].strip())
        if end >= len(text):
            return chunks
        # Start the overlap on a word boundary too, otherwise the next chunk begins mid-word.
        space = text.find(" ", end - overlap, end)
        start = space + 1 if space > start else end


def read_pdf(data: bytes, filename: str) -> list[Chunk]:
    doc_id = hashlib.sha256(data).hexdigest()[:16]
    try:
        reader = PdfReader(io.BytesIO(data))
        pages = [page.extract_text() or "" for page in reader.pages]
    except PdfReadError as e:
        raise IngestError(f"{filename}: not a readable PDF ({e})") from e
    chunks = []
    # shortcut: chunks never span pages, so a sentence crossing a page break is split; fine for retrieval, revisit if answers miss context.
    for page_no, page_text in enumerate(pages, start=1):
        for i, text in enumerate(split_text(page_text)):
            chunks.append(Chunk(f"{doc_id}-{page_no}-{i}", doc_id, filename, page_no, text))
    if not chunks:
        raise IngestError(f"{filename}: no extractable text (scanned PDFs are not supported)")
    return chunks
