"""Bentuk data yang dipakai bersama oleh API, LLM, dan pengaman."""
from datetime import date
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator

Produk = Literal["hp", "laptop", "tv"]
Komponen = Literal["unit utama", "baterai", "aksesori bawaan"]
Status = Literal["Kemungkinan ditanggung", "Kemungkinan tidak ditanggung", "Perlu dicek"]


class Penilaian(BaseModel):
    """Perkiraan awal garansi untuk pelanggan."""

    komponen: Komponen
    status: Status
    alasan: str
    sumber: list[str]
    langkah: str


class QueryRequest(BaseModel):
    produk: Produk
    keluhan: str = Field(..., min_length=3, max_length=1000)
    tanggal_beli: Optional[date] = None

    @field_validator("tanggal_beli")
    @classmethod
    def cek_tanggal(cls, value):
        if value and value > date.today():
            raise ValueError("Tanggal pembelian tidak boleh di masa depan")
        return value


class Sumber(BaseModel):
    kode: str
    judul: str
    dokumen: str
    isi: str


class Garansi(BaseModel):
    komponen: Komponen
    bulan: int
    tanggal_beli: date
    berakhir: date
    hari_ini: date
    sisa_hari: int


class QueryResponse(BaseModel):
    status: Status
    alasan: str
    sumber: list[Sumber]
    langkah: str
    garansi: Optional[Garansi] = Field(None, description="Kosong jika tanggal pembelian tidak diketahui")
    dikoreksi: bool = Field(description="True jika status dari LLM diubah oleh pengaman")
