"""Hitungan masa garansi. Semuanya dihitung kode, bukan LLM."""
import re
from calendar import monthrange
from dataclasses import dataclass
from datetime import date
from typing import Optional

from langchain_core.documents import Document

# Pasal yang memuat lama garansi tiap komponen. Angkanya dibaca dari PDF, tidak ditulis ulang di sini.
PASAL_KOMPONEN = {
    "laptop": {"unit utama": "KG-2.1", "baterai": "KG-3.5", "aksesori bawaan": "KG-2.4"},
    "hp": {"unit utama": "KG-2.2", "baterai": "KG-3.5", "aksesori bawaan": "KG-2.4"},
    "tv": {"unit utama": "KG-2.3", "aksesori bawaan": "KG-2.4"},
}
PASAL_CARA_HITUNG = "KG-2.5"


def pasal_wajib(produk: str) -> list[str]:
    """Pasal masa garansi yang selalu ikut diambil, walaupun keluhan tidak menyebutnya."""
    return [*PASAL_KOMPONEN[produk].values(), PASAL_CARA_HITUNG]


def tambah_bulan(tanggal: date, bulan: int) -> date:
    """Tanggal yang sama beberapa bulan kemudian, atau hari terakhir bulan itu jika tanggalnya tidak ada."""
    tahun, indeks = divmod(tanggal.year * 12 + tanggal.month - 1 + bulan, 12)
    return date(tahun, indeks + 1, min(tanggal.day, monthrange(tahun, indeks + 1)[1]))


def hitung_usia(tanggal_beli: Optional[date], hari_ini: Optional[date] = None) -> str:
    if tanggal_beli is None:
        return "tidak diketahui"
    hari_ini = hari_ini or date.today()
    bulan = (hari_ini.year - tanggal_beli.year) * 12 + hari_ini.month - tanggal_beli.month
    if tambah_bulan(tanggal_beli, bulan) > hari_ini:
        bulan -= 1
    lewat = "tepat" if tambah_bulan(tanggal_beli, bulan) == hari_ini else "lebih"
    return f"{bulan} bulan {lewat} ({(hari_ini - tanggal_beli).days} hari)"


@dataclass(frozen=True)
class MasaGaransi:
    komponen: str
    pasal: str
    bulan: int
    tanggal_beli: Optional[date]
    hari_ini: date

    @property
    def berakhir(self) -> Optional[date]:
        return tambah_bulan(self.tanggal_beli, self.bulan) if self.tanggal_beli else None

    @property
    def berlaku(self) -> Optional[bool]:
        """None jika tanggal pembelian tidak diketahui. Hari terakhir masih berlaku (KG-2.5)."""
        return self.hari_ini <= self.berakhir if self.tanggal_beli else None

    def __str__(self) -> str:
        keterangan = {True: "masih berlaku", False: "sudah habis", None: "tidak diketahui"}
        return f"{self.komponen} {self.bulan} bulan ({keterangan[self.berlaku]})"


def hitung_garansi(
    produk: str, docs: dict[str, Document], tanggal_beli: Optional[date], hari_ini: Optional[date] = None
) -> dict[str, MasaGaransi]:
    """Masa garansi tiap komponen. Komponen yang pasalnya tidak terbaca tidak ikut dikembalikan."""
    hasil = {}
    for komponen, kode in PASAL_KOMPONEN[produk].items():
        match = kode in docs and re.search(r"adalah (\d+) bulan", docs[kode].page_content)
        if match:
            hasil[komponen] = MasaGaransi(komponen, kode, int(match.group(1)), tanggal_beli, hari_ini or date.today())
    return hasil
