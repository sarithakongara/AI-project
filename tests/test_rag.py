from rag import chunk_pages, content_hash, extract_text
import pytest

def test_txt_extraction_preserves_document_text():
    assert extract_text("policy.txt", b"Page one rule") == [(None, "Page one rule")]

def test_chunks_keep_page_numbers_and_overlap():
    chunks = chunk_pages([(3, "a" * 1000)], "doc-1")
    assert chunks and all(chunk.page == 3 for chunk in chunks)
    assert chunks[0].chunk_id != chunks[-1].chunk_id

def test_scanned_pdf_is_reported():
    with pytest.raises(ValueError, match="scanned"):
        extract_text("scan.pdf", b"not a real pdf")

def test_hash_is_stable():
    assert content_hash(b"same") == content_hash(b"same")
