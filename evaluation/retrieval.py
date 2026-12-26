"""Ukur apakah pencarian menemukan pasal dasar tiap kasus di cases.json.

python -m evaluation.retrieval    hanya memakai Pinecone, tidak memakai kuota Groq
"""
import json
from pathlib import Path

from src.assessor import ClaimAssessor
from src.vector_store import connect
from src.warranty import pasal_wajib

FOLDER = Path(__file__).parent
BATAS = 30


def main():
    kasus = json.loads((FOLDER / "cases.json").read_text(encoding="utf-8"))
    assessor = ClaimAssessor(connect(), chain=object())  # LLM tidak dipakai di sini
    hasil = {}
    for k in kasus:
        urutan = [d.metadata["kode"] for d in assessor.cari_mirip(k["produk"], k["keluhan"], k=BATAS)]
        hasil[k["id"]] = {
            "dasar": k["dasar"],
            "peringkat": urutan.index(k["dasar"]) + 1 if k["dasar"] in urutan else None,
            "pasal_wajib": k["dasar"] in pasal_wajib(k["produk"]),
            "lima_teratas": urutan[:5],
        }
    (FOLDER / "retrieval.json").write_text(json.dumps(hasil, ensure_ascii=False, indent=2), encoding="utf-8")

    def ketemu(h, n):
        return h["peringkat"] is not None and h["peringkat"] <= n

    for n in (1, 3, 5, 10):
        print(f"{n} teratas: {sum(ketemu(h, n) for h in hasil.values())}/{len(hasil)}")
    print(f"5 teratas + pasal wajib: {sum(ketemu(h, 5) or h['pasal_wajib'] for h in hasil.values())}/{len(hasil)}")


if __name__ == "__main__":
    main()
