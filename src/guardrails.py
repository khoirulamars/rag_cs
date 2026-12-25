"""Pengaman: memeriksa jawaban LLM sebelum ditampilkan ke pelanggan."""
import re
from typing import Optional

from src.schemas import Penilaian
from src.warranty import PASAL_CARA_HITUNG, PASAL_KOMPONEN, MasaGaransi, hitung_usia

PASAL_SETELAH_PERBAIKAN = "KG-2.6"
NAMA_PRODUK = {"laptop": "laptop", "hp": "HP", "tv": "TV"}

LANGKAH_ISI_TANGGAL = (
    "Isi tanggal beli sesuai nota, lalu kirim lagi ya, Kak. Kalau notanya hilang, data pembelian bisa dicari "
    "dengan nomor telepon atau nomor seri barang."
)
LANGKAH_PERIKSA = (
    "Bawa barang dan nota pembeliannya ke servis Toko Elektra ya, Kak. Teknisi kami akan memeriksanya dulu "
    "sebelum memastikan garansinya."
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
            "Kami belum punya cukup informasi untuk memperkirakan garansinya.",
            LANGKAH_ISI_TANGGAL,
        ), sumber
    if garansi.berlaku:
        return penilaian, sumber
    if PASAL_SETELAH_PERBAIKAN in sumber:
        # Hasil perbaikan bisa tetap dijamin 30 hari walaupun masa garansi awal sudah habis.
        return _ubah(
            penilaian, "Perlu dicek",
            "Masa garansi awalnya sudah habis, tetapi hasil perbaikan sebelumnya mungkin masih dijamin.",
            LANGKAH_PERIKSA,
        ), sumber
    nama = NAMA_PRODUK[produk] if garansi.komponen == "unit utama" else garansi.komponen
    return _ubah(
        penilaian, "Kemungkinan tidak ditanggung",
        f"Masa garansi {nama} {garansi.bulan} bulan, sedangkan usia pembelian sudah "
        f"{hitung_usia(garansi.tanggal_beli, garansi.hari_ini)}.",
        "Barangnya tetap bisa diperbaiki lewat servis berbayar, Kak. Teknisi akan memeriksa dan memberi tahu "
        "perkiraan biayanya dulu sebelum perbaikan dimulai.",
    ), [garansi.pasal, PASAL_CARA_HITUNG]


def _periksa_tidak_ditanggung(penilaian, sumber, produk, garansi):
    # Pasal masa garansi saja tidak cukup untuk menolak kalau garansinya belum terbukti habis.
    hanya_masa_garansi = set(sumber) <= {PASAL_KOMPONEN[produk]["unit utama"], PASAL_CARA_HITUNG}
    terbukti_habis = garansi is not None and garansi.berlaku is False
    if not sumber or (hanya_masa_garansi and not terbukti_habis):
        return _ubah(
            penilaian, "Perlu dicek",
            "Penyebab kerusakannya belum bisa dipastikan dari cerita ini, jadi perlu dicek teknisi.",
            LANGKAH_PERIKSA,
        ), sumber
    return penilaian, sumber


def _ubah(penilaian: Penilaian, status: str, alasan: str, langkah: str) -> Penilaian:
    return penilaian.model_copy(update={"status": status, "alasan": alasan, "langkah": langkah})


def tambah_peringatan(keluhan: str, langkah: str) -> str:
    """Baterai menggembung berbahaya, jadi peringatannya (FAQ-14) tidak boleh bergantung pada LLM."""
    if BATERAI_MENGGEMBUNG.search(keluhan) and not SUDAH_DIPERINGATKAN.search(langkah):
        return f"{PERINGATAN_BATERAI} {langkah}"
    return langkah
