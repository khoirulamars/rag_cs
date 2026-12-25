"""Membaca PDF aturan garansi dan memotongnya per pasal."""
import re
from pathlib import Path

from langchain_core.documents import Document
from pypdf import PdfReader

from src.config import PDF_DIR

SEMUA_PRODUK = ["hp", "laptop", "tv"]
AWAL_BAGIAN = re.compile(r"(?=\[(?:KG|FAQ|PP)-[\d.]+\])")
FORMAT_BAGIAN = re.compile(r"\[(.+?)\] (.+?) Kategori: ((?:hp|laptop|tv|semua)(?:, (?:hp|laptop|tv))*) (.+)")


def load_chunks(pdf_dir: Path = PDF_DIR) -> list[Document]:
    """Baca PDF dan potong per kode bagian, misalnya [KG-4.2]."""
    chunks = []
    for path in sorted(pdf_dir.glob("*.pdf")):
        text = "\n".join(page.extract_text() for page in PdfReader(path).pages)
        for part in AWAL_BAGIAN.split(text)[1:]:
            part = re.sub(r"\s+", " ", part).strip()
            match = FORMAT_BAGIAN.match(part)
            if not match:
                raise ValueError(f"Format bagian tidak sesuai di {path.name}: {part[:80]}")
            kode, judul, kategori, isi = match.groups()
            chunks.append(Document(
                id=kode,
                page_content=f"{judul}\n{isi}",
                metadata={
                    "kode": kode,
                    "judul": judul,
                    "dokumen": path.name,
                    "kategori": SEMUA_PRODUK if kategori == "semua" else kategori.split(", "),
                },
            ))
    if not chunks:
        raise ValueError(f"Tidak ada bagian yang terbaca di {pdf_dir}")
    kode = [c.id for c in chunks]
    if len(kode) != len(set(kode)):
        raise ValueError("Ada kode bagian yang dipakai lebih dari sekali")
    return chunks
