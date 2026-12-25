"""Alur penilaian klaim: cari aturan, hitung garansi, tanya LLM, lalu periksa jawabannya."""
from datetime import date
from typing import Optional

from langchain_core.documents import Document
from langchain_core.prompts import ChatPromptTemplate
from langchain_groq import ChatGroq

from src.config import LLM_MODEL
from src.guardrails import periksa, tambah_peringatan
from src.prompt import human_prompt, system_prompt
from src.schemas import Garansi, Penilaian, QueryResponse, Sumber
from src.warranty import PASAL_KOMPONEN, MasaGaransi, hitung_garansi, hitung_usia, pasal_wajib


def buat_chain():
    # Paket gratis Groq dibatasi per menit. Percobaan ulang menunggu sesuai arahan server Groq.
    llm = ChatGroq(model=LLM_MODEL, temperature=0, max_retries=6)
    prompt = ChatPromptTemplate.from_messages([("system", system_prompt), ("human", human_prompt)])
    return prompt | llm.with_structured_output(Penilaian, method="json_schema")


def susun_konteks(docs: dict[str, Document]) -> str:
    return "\n\n".join(f"[{kode}] {d.page_content}" for kode, d in docs.items())


class ClaimAssessor:
    def __init__(self, vector_store, chain=None):
        self.vector_store = vector_store
        self.chain = chain or buat_chain()

    def cari_mirip(self, produk: str, keluhan: str, k: int = 5) -> list[Document]:
        return self.vector_store.similarity_search(
            f"{produk}: {keluhan}", k=k, filter={"kategori": {"$in": [produk]}}
        )

    def cari_aturan(self, produk: str, keluhan: str) -> dict[str, Document]:
        """Pasal masa garansi yang wajib ada, ditambah bagian yang paling mirip dengan keluhan."""
        wajib = pasal_wajib(produk)
        docs = self.vector_store.similarity_search(
            f"masa garansi {produk}", k=len(wajib), filter={"kode": {"$in": wajib}}
        )
        return {d.metadata["kode"]: d for d in docs + self.cari_mirip(produk, keluhan)}

    def nilai(self, produk: str, keluhan: str, tanggal_beli: Optional[date] = None) -> QueryResponse:
        docs = self.cari_aturan(produk, keluhan)
        garansi = hitung_garansi(produk, docs, tanggal_beli)
        awal = self.chain.invoke({
            "context": susun_konteks(docs),
            "produk": produk,
            "usia": hitung_usia(tanggal_beli),
            "masa_garansi": "; ".join(str(g) for g in garansi.values()),
            "keluhan": keluhan,
        })

        komponen = awal.komponen if awal.komponen in PASAL_KOMPONEN[produk] else "unit utama"
        # Kode pasal yang tidak ada di hasil pencarian dibuang, karena bisa jadi karangan LLM.
        dikutip = [k for k in dict.fromkeys(s.strip("[] ") for s in awal.sumber) if k in docs]
        akhir, sumber = periksa(awal, dikutip, produk, garansi.get(komponen))

        return QueryResponse(
            status=akhir.status,
            alasan=akhir.alasan,
            sumber=[_sumber(docs[k]) for k in sumber if k in docs],
            draf_balasan=tambah_peringatan(keluhan, akhir.draf_balasan),
            garansi=_garansi(garansi.get(komponen)),
            dikoreksi=akhir.status != awal.status,
        )


def _sumber(doc: Document) -> Sumber:
    meta = doc.metadata
    return Sumber(
        kode=meta["kode"], judul=meta["judul"], dokumen=meta["dokumen"], isi=doc.page_content.split("\n", 1)[-1]
    )


def _garansi(masa: Optional[MasaGaransi]) -> Optional[Garansi]:
    if masa is None or masa.berakhir is None:
        return None
    return Garansi(
        komponen=masa.komponen,
        bulan=masa.bulan,
        tanggal_beli=masa.tanggal_beli,
        berakhir=masa.berakhir,
        hari_ini=masa.hari_ini,
        sisa_hari=(masa.berakhir - masa.hari_ini).days,
    )
