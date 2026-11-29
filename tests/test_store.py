from app.ingest import read_pdf
from app.store import Store, rrf
from tests.fakes import keyword_embed, keyword_rerank
from tests.pdfs import make_pdf


def test_duplicate_upload_is_skipped_and_search_covers_every_document(tmp_path):
    store = Store(tmp_path, embed=keyword_embed, rerank=keyword_rerank)
    alice = read_pdf(make_pdf(["Alice follows the rabbit.", "Alice grows tall."]), "alice.pdf")
    holmes = read_pdf(make_pdf(["Holmes smokes a pipe."]), "holmes.pdf")

    assert store.add(alice) is True
    assert store.add(holmes) is True
    assert store.add(alice) is False

    docs = {d["document"]: d for d in store.documents()}
    assert docs["alice.pdf"]["chunks"] == 2 and docs["alice.pdf"]["pages"] == 2
    assert docs["holmes.pdf"]["chunks"] == 1

    hits = store.search("Where did the rabbit go?")
    assert hits[0].chunk.document == "alice.pdf" and hits[0].chunk.page == 1
    assert {h.chunk.document for h in hits} == {"alice.pdf", "holmes.pdf"}


def test_rrf_prefers_items_ranked_well_by_both_searches():
    by_vector = ["a", "b", "c"]
    by_words = ["c", "d"]  # e.g. an exact name match the embedding ranked low

    fused = rrf(by_vector, by_words)

    assert fused[0] == "c"  # in both lists beats first place in only one
    assert set(fused) == {"a", "b", "c", "d"}
    assert fused.index("d") > fused.index("a")
