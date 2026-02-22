from pathlib import Path

import pytest

from stablecoin_agent.documents import UnsupportedDocument, read_invoice
from stablecoin_agent.llm.offline import extract

EXAMPLES = Path(__file__).parent.parent / "examples"


def test_text_invoice() -> None:
    assert "INV-2026-0042" in read_invoice(EXAMPLES / "invoice-acme.txt")


def test_pdf_invoice() -> None:
    pytest.importorskip("pypdf")
    text = read_invoice(EXAMPLES / "invoice-pixelforge.pdf")
    f = extract(text)
    assert f["invoice_id"] == "PFS-2026-007"
    assert f["amount"] == "285.00"
    assert f["payee_address"] == "0xdbF03B407c01E7cD3CBea99509d93f8DDDC8C6FB"


def test_unknown_type(tmp_path: Path) -> None:
    p = tmp_path / "x.docx"
    p.write_bytes(b"PK")
    with pytest.raises(UnsupportedDocument):
        read_invoice(p)


def test_empty_file(tmp_path: Path) -> None:
    p = tmp_path / "x.txt"
    p.write_text("   \n")
    with pytest.raises(UnsupportedDocument, match="no text"):
        read_invoice(p)
