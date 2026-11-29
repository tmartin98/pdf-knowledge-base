from itertools import pairwise

import pytest

from app.ingest import IngestError, read_pdf, split_text
from tests.pdfs import make_pdf


def test_split_text_overlaps_and_keeps_words_whole():
    words = [f"word{i}" for i in range(400)]
    chunks = split_text(" ".join(words), size=200, overlap=50)

    assert len(chunks) > 1
    assert all(len(c) <= 200 for c in chunks)
    for a, b in pairwise(chunks):
        assert a.split()[-1] in b.split()[:10]  # the tail of a chunk repeats at the start of the next
    joined = set(" ".join(chunks).split())
    assert joined == set(words)  # nothing lost, no word cut in half


def test_read_pdf_keeps_page_numbers_and_document_name():
    data = make_pdf(["Alice met the White Rabbit.", "", "Holmes lit his pipe."])

    chunks = read_pdf(data, "book.pdf")

    assert [(c.page, c.text) for c in chunks] == [
        (1, "Alice met the White Rabbit."),
        (3, "Holmes lit his pipe."),
    ]
    assert {c.document for c in chunks} == {"book.pdf"}
    assert len({c.id for c in chunks}) == 2


def test_same_file_gets_same_ids():
    data = make_pdf(["Some text."])
    assert read_pdf(data, "a.pdf")[0].id == read_pdf(data, "b.pdf")[0].id


def test_pdf_without_text_is_rejected():
    with pytest.raises(IngestError, match="no extractable text"):
        read_pdf(make_pdf(["", ""]), "scan.pdf")


def test_non_pdf_is_rejected():
    with pytest.raises(IngestError, match="not a readable PDF"):
        read_pdf(b"hello", "fake.pdf")
