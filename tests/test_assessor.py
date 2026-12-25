"""Tes alur penilaian dan pengaman. Pinecone dan Groq diganti tiruan."""
import unittest
from datetime import date, timedelta

from src.assessor import ClaimAssessor
from src.documents import load_chunks
from src.guardrails import PERINGATAN_BATERAI, tambah_peringatan
from src.schemas import Penilaian
from src.warranty import PASAL_KOMPONEN, pasal_wajib

DOCS = {c.metadata["kode"]: c for c in load_chunks()}
DITANGGUNG, TIDAK, CEK = "Kemungkinan ditanggung", "Kemungkinan tidak ditanggung", "Perlu dicek"


class TokoTiruan:
    """Pasal wajib diambil lewat kode, sisanya selalu dokumen yang sama."""

    def similarity_search(self, query, k, filter):
        kode = filter["kode"]["$in"] if "kode" in filter else ["KG-4.2", "KG-2.6", "KG-6.1"]
        return [DOCS[x] for x in kode][:k]


class LLMTiruan:
    def __init__(self, hasil):
        self.hasil = hasil

    def invoke(self, data):
        self.data = data
        return self.hasil


def nilai(status, sumber, usia_hari=None, produk="laptop", komponen="unit utama"):
    llm = LLMTiruan(Penilaian(komponen=komponen, status=status, alasan="asli", sumber=sumber, langkah="asli"))
    tanggal = None if usia_hari is None else date.today() - timedelta(days=usia_hari)
    return ClaimAssessor(TokoTiruan(), llm).nilai(produk, "keluhan", tanggal), llm.data


def status(*args, **kwargs):
    return nilai(*args, **kwargs)[0].status


class TesPengaman(unittest.TestCase):
    def test_penilaian_yang_benar_tidak_diubah(self):
        for args in [
            (DITANGGUNG, ["KG-2.1"], 60),
            (TIDAK, ["KG-4.2"]),
            (TIDAK, ["KG-2.1"], 1095),
            (TIDAK, ["KG-3.5"], 240, "hp", "baterai"),
            (CEK, []),
        ]:
            hasil = nilai(*args)[0]
            self.assertEqual((hasil.status, hasil.alasan, hasil.dikoreksi), (args[0], "asli", False), args)

    def test_ditanggung_padahal_garansi_habis(self):
        hasil = nilai(DITANGGUNG, ["KG-3.2"], 1095)[0]
        self.assertEqual((hasil.status, [s.kode for s in hasil.sumber]), (TIDAK, ["KG-2.1", "KG-2.5"]))
        self.assertTrue(hasil.dikoreksi)
        self.assertNotEqual(hasil.langkah, "asli")

    def test_masa_garansi_mengikuti_komponen(self):
        self.assertEqual(status(DITANGGUNG, ["KG-3.5"], 240, "hp", "baterai"), TIDAK)
        self.assertEqual(status(DITANGGUNG, ["KG-2.4"], 240, "tv", "aksesori bawaan"), TIDAK)
        self.assertEqual(status(DITANGGUNG, ["KG-2.2"], 240, "hp"), DITANGGUNG)
        self.assertEqual(status(DITANGGUNG, ["KG-2.3"], 600, "tv"), DITANGGUNG)

    def test_ditanggung_tanpa_tanggal_atau_sumber(self):
        self.assertEqual(status(DITANGGUNG, ["KG-2.1"]), CEK)
        hasil = nilai(DITANGGUNG, ["KG-9.9"], 60)[0]
        self.assertEqual((hasil.status, hasil.sumber), (CEK, []))

    def test_jaminan_setelah_perbaikan_dicek_manual(self):
        self.assertEqual(status(DITANGGUNG, ["KG-2.6"], 380), CEK)

    def test_tidak_ditanggung_harus_punya_dasar(self):
        self.assertEqual(status(TIDAK, [], 60), CEK)
        self.assertEqual(status(TIDAK, ["KG-2.1"], 60), CEK)
        self.assertEqual(status(TIDAK, ["KG-2.1"]), CEK)

    def test_peringatan_baterai_menggembung(self):
        self.assertIn(PERINGATAN_BATERAI, tambah_peringatan("Baterai HP menggembung", "Terima kasih, Kak."))
        self.assertIn(PERINGATAN_BATERAI, tambah_peringatan("baterainya gembung", "Terima kasih, Kak."))
        sudah = "Mohon berhenti memakai dan mengisi daya HP, Kak."
        self.assertEqual(tambah_peringatan("Baterai HP menggembung", sudah), sudah)
        sudah = "Kami sarankan untuk tidak mengisi daya atau menyalakan HP."
        self.assertEqual(tambah_peringatan("Baterai HP menggembung", sudah), sudah)
        self.assertTrue(tambah_peringatan("Baterai HP menggembung", "Bawa ke servis.").startswith(PERINGATAN_BATERAI))
        self.assertEqual(tambah_peringatan("Baterai boros tapi tidak menggembung", "Halo."), "Halo.")


class TesAlur(unittest.TestCase):
    def test_pasal_masa_garansi_selalu_dikirim_ke_llm(self):
        for produk in PASAL_KOMPONEN:
            data = nilai(CEK, [], 240, produk)[1]
            for kode in pasal_wajib(produk):
                self.assertIn(f"[{kode}]", data["context"])
        self.assertIn("aksesori bawaan 6 bulan (sudah habis)", data["masa_garansi"])
        self.assertIn("unit utama 24 bulan (masih berlaku)", data["masa_garansi"])

    def test_data_untuk_tampilan(self):
        hasil = nilai(DITANGGUNG, ["KG-2.1"], 30)[0]
        self.assertEqual((hasil.garansi.bulan, hasil.garansi.komponen), (12, "unit utama"))
        self.assertGreater(hasil.garansi.sisa_hari, 300)
        self.assertTrue(hasil.sumber[0].isi.startswith("Masa garansi laptop adalah 12 bulan"))
        self.assertIsNone(nilai(CEK, [])[0].garansi)


if __name__ == "__main__":
    unittest.main()
