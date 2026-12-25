"""Pengaman: memeriksa jawaban LLM sebelum ditampilkan ke agen CS."""
import re
from typing import Optional

from src.schemas import Penilaian
from src.warranty import PASAL_CARA_HITUNG, PASAL_KOMPONEN, MasaGaransi, hitung_usia

PASAL_SETELAH_PERBAIKAN = "KG-2.6"
NAMA_PRODUK = {"laptop": "laptop", "hp": "HP", "tv": "TV"}

DRAF_MINTA_TANGGAL = (
    "Terima kasih informasinya, Kak. Boleh kami minta tanggal pembelian atau foto notanya "
    "supaya kami bisa mengecek garansinya?"
)
DRAF_PERIKSA = (
    "Terima kasih informasinya, Kak. Supaya bisa kami pastikan, boleh kami minta foto nota dan sedikit cerita "
    "tentang awal kerusakannya? Barangnya juga perlu diperiksa teknisi kami terlebih dahulu."
)

BATERAI_MENGGEMBUNG = re.compile(r"(?<!tidak )\b(?:(?:meng)?gembung|(?:me)?kembung|(?:mem)?bengkak)", re.I)
SUDAH_DIPERINGATKAN = re.compile(r"(?:berhenti|hentikan|jangan|tidak)\b.*(?:mengisi|isi daya|mengecas|charge)", re.I | re.S)
PERINGATAN_BATERAI = "Demi keamanan, mohon berhenti memakai dan mengisi daya perangkatnya dulu ya, Kak."


def periksa(
    penilaian: Penilaian, sumber: list[str], produk: str, garansi: Optional[MasaGaransi]
) -> tuple[Penilaian, list[str]]:
    """Koreksi status yang tidak punya dasar atau bertentangan dengan masa garansi.

    `sumber` hanya berisi kode pasal yang benar-benar diambil dari dokumen.
    """
    if penilaian.status == "Kemungkinan ditanggung":
        return _periksa_ditanggung(penilaian, sumber, produk, garansi)
    if penilaian.status == "Kemungkinan tidak ditanggung":
        return _periksa_tidak_ditanggung(penilaian, sumber, produk, garansi)
    return penilaian, sumber


def _periksa_ditanggung(penilaian, sumber, produk, garansi):
    if garansi is None or garansi.berlaku is None or (garansi.berlaku and not sumber):
        return _ubah(
            penilaian, "Perlu dicek",
            "Tanggal pembelian atau aturan pendukung belum tersedia, jadi klaim belum bisa dinilai.",
            DRAF_MINTA_TANGGAL,
        ), sumber
    if garansi.berlaku:
        return penilaian, sumber
    if PASAL_SETELAH_PERBAIKAN in sumber:
        # Hasil perbaikan bisa tetap dijamin 30 hari walaupun masa garansi awal sudah habis.
        return _ubah(
            penilaian, "Perlu dicek",
            "Masa garansi awal sudah habis, tetapi hasil perbaikan mungkin masih dijamin. Cek riwayat perbaikannya.",
            DRAF_PERIKSA,
        ), sumber
    nama = NAMA_PRODUK[produk] if garansi.komponen == "unit utama" else garansi.komponen
    return _ubah(
        penilaian, "Kemungkinan tidak ditanggung",
        f"Masa garansi {nama} {garansi.bulan} bulan, sedangkan usia pembelian sudah "
        f"{hitung_usia(garansi.tanggal_beli, garansi.hari_ini)}.",
        f"Terima kasih informasinya, Kak. Berdasarkan tanggal pembeliannya, masa garansi {nama} kemungkinan sudah "
        "habis. Barang tetap bisa diperiksa lewat servis berbayar, dan biayanya akan kami informasikan dulu "
        "sebelum perbaikan dimulai.",
    ), [garansi.pasal, PASAL_CARA_HITUNG]


def _periksa_tidak_ditanggung(penilaian, sumber, produk, garansi):
    # Pasal masa garansi saja tidak cukup untuk menolak kalau garansinya belum terbukti habis.
    hanya_masa_garansi = set(sumber) <= {PASAL_KOMPONEN[produk]["unit utama"], PASAL_CARA_HITUNG}
    terbukti_habis = garansi is not None and garansi.berlaku is False
    if not sumber or (hanya_masa_garansi and not terbukti_habis):
        return _ubah(
            penilaian, "Perlu dicek",
            "Tidak ada aturan yang cukup kuat untuk menolak klaim ini, jadi perlu dicek lebih lanjut.",
            DRAF_PERIKSA,
        ), sumber
    return penilaian, sumber


def _ubah(penilaian: Penilaian, status: str, alasan: str, draf: str) -> Penilaian:
    return penilaian.model_copy(update={"status": status, "alasan": alasan, "draf_balasan": draf})


def tambah_peringatan(keluhan: str, draf: str) -> str:
    """Baterai menggembung berbahaya, jadi peringatannya (FAQ-14) tidak boleh bergantung pada LLM."""
    if BATERAI_MENGGEMBUNG.search(keluhan) and not SUDAH_DIPERINGATKAN.search(draf):
        return f"{draf.rstrip()} {PERINGATAN_BATERAI}"
    return draf
