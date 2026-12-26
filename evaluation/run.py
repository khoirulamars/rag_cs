"""Bandingkan RAG biasa dengan sistem ini pada kasus di cases.json, memakai Pinecone dan Groq asli.

python -m evaluation.run            lanjutkan evaluasi, kasus yang sudah ada hasilnya dilewati
python -m evaluation.run --ulang    mulai dari awal, misalnya setelah mengubah prompt atau PDF

Yang dibandingkan:
- rag_biasa : 5 bagian termirip dan usia pembelian, lalu LLM menyimpulkan sendiri masa garansinya.
- llm       : LLM dengan pasal masa garansi dan hitungan dari kode, sebelum pengaman.
- akhir     : hasil llm setelah diperiksa pengaman. Ini yang dilihat pelanggan.
- tanpa_hitungan : pasal masa garansi disertakan, tetapi masa garansinya disimpulkan LLM. Hanya untuk kasus yang
  salah di RAG biasa, supaya terlihat apa yang memperbaikinya tanpa menghabiskan kuota Groq.
"""
import json
import sys
from datetime import date, timedelta
from pathlib import Path

from src.assessor import ClaimAssessor, buat_chain, susun_konteks
from src.vector_store import connect
from src.warranty import hitung_usia

FOLDER = Path(__file__).parent
FILE_HASIL = FOLDER / "results.json"
VARIAN = {"rag_biasa": "RAG biasa", "llm": "+ masa garansi dihitung kode", "akhir": "+ pengaman"}


class Perekam:
    """Meneruskan panggilan ke LLM sambil menyimpan jawaban aslinya."""

    def __init__(self, chain):
        self.chain = chain

    def invoke(self, data):
        self.jawaban = self.chain.invoke(data)
        return self.jawaban


def nilai_tanpa_hitungan(chain, kasus, tanggal, docs):
    return chain.invoke({
        "context": susun_konteks(docs),
        "produk": kasus["produk"],
        "usia": hitung_usia(tanggal),
        "masa_garansi": "tidak dihitung sistem, simpulkan dari aturan",
        "keluhan": kasus["keluhan"],
    }).status


def ringkas(kasus, hasil):
    print()
    for varian, nama in VARIAN.items():
        selesai = [k for k in kasus if varian in hasil.get(k["id"], {})]
        salah = [k["id"] for k in selesai if hasil[k["id"]][varian] != k["harapan"]]
        print(f"{nama:<30} {len(selesai) - len(salah)}/{len(selesai)} sesuai  {'beda: ' + ', '.join(salah) if salah else ''}")


def main():
    kasus = json.loads((FOLDER / "cases.json").read_text(encoding="utf-8"))
    lanjut = FILE_HASIL.exists() and "--ulang" not in sys.argv
    hasil = json.loads(FILE_HASIL.read_text(encoding="utf-8")) if lanjut else {}

    chain = buat_chain()
    perekam = Perekam(chain)
    assessor = ClaimAssessor(connect(), perekam)

    def simpan():
        # Disimpan tiap kasus, supaya evaluasi bisa dilanjutkan kalau kuota Groq habis di tengah jalan.
        FILE_HASIL.write_text(json.dumps(hasil, ensure_ascii=False, indent=2), encoding="utf-8")

    def tanggal(k):
        return None if k["usia_hari"] is None else date.today() - timedelta(days=k["usia_hari"])

    try:
        for k in kasus:
            catatan = hasil.setdefault(k["id"], {})
            if "akhir" not in catatan:
                akhir = assessor.nilai(k["produk"], k["keluhan"], tanggal(k))
                catatan.update(
                    llm=perekam.jawaban.status,
                    akhir=akhir.status,
                    sumber=[s.kode for s in akhir.sumber],
                    alasan=akhir.alasan,
                    langkah=akhir.langkah,
                )
                simpan()
                print(k["id"], "sistem ini:", "sesuai" if akhir.status == k["harapan"] else akhir.status, flush=True)
        for k in kasus:
            catatan = hasil[k["id"]]
            if "rag_biasa" not in catatan:
                docs = {d.metadata["kode"]: d for d in assessor.cari_mirip(k["produk"], k["keluhan"])}
                catatan["rag_biasa"] = nilai_tanpa_hitungan(chain, k, tanggal(k), docs)
                simpan()
                print(k["id"], "RAG biasa:", "sesuai" if catatan["rag_biasa"] == k["harapan"] else catatan["rag_biasa"], flush=True)
        for k in kasus:
            catatan = hasil[k["id"]]
            if catatan["rag_biasa"] != k["harapan"] and "tanpa_hitungan" not in catatan:
                docs = assessor.cari_aturan(k["produk"], k["keluhan"])
                catatan["tanpa_hitungan"] = nilai_tanpa_hitungan(chain, k, tanggal(k), docs)
                simpan()
                print(k["id"], "tanpa hitungan:", "sesuai" if catatan["tanpa_hitungan"] == k["harapan"] else catatan["tanpa_hitungan"], flush=True)
    finally:
        ringkas(kasus, hasil)


if __name__ == "__main__":
    main()
