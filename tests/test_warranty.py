import unittest
from datetime import date

from src.documents import load_chunks
from src.warranty import MasaGaransi, hitung_garansi, hitung_usia, tambah_bulan

DOCS = {c.metadata["kode"]: c for c in load_chunks()}


class TesMasaGaransi(unittest.TestCase):
    def test_lama_garansi_terbaca_dari_pdf(self):
        harapan = {
            "laptop": {"unit utama": 12, "baterai": 6, "aksesori bawaan": 6},
            "hp": {"unit utama": 12, "baterai": 6, "aksesori bawaan": 6},
            "tv": {"unit utama": 24, "aksesori bawaan": 6},
        }
        for produk, bulan in harapan.items():
            self.assertEqual({k: g.bulan for k, g in hitung_garansi(produk, DOCS, None).items()}, bulan)

    def test_hari_terakhir_masih_berlaku(self):
        beli = date(2026, 1, 10)  # Contoh di KG-2.5
        self.assertTrue(MasaGaransi("unit utama", "KG-2.1", 12, beli, date(2027, 1, 10)).berlaku)
        self.assertFalse(MasaGaransi("unit utama", "KG-2.1", 12, beli, date(2027, 1, 11)).berlaku)

    def test_tanpa_tanggal_beli(self):
        masa = MasaGaransi("baterai", "KG-3.5", 6, None, date(2026, 1, 1))
        self.assertIsNone(masa.berlaku)
        self.assertEqual(str(masa), "baterai 6 bulan (tidak diketahui)")


class TesTanggal(unittest.TestCase):
    def test_akhir_bulan(self):
        self.assertEqual(tambah_bulan(date(2026, 8, 31), 6), date(2027, 2, 28))
        self.assertEqual(tambah_bulan(date(2024, 2, 29), 12), date(2025, 2, 28))
        self.assertEqual(tambah_bulan(date(2026, 12, 15), 12), date(2027, 12, 15))

    def test_usia(self):
        self.assertEqual(hitung_usia(None), "tidak diketahui")
        self.assertEqual(hitung_usia(date(2026, 1, 10), date(2027, 1, 10)), "12 bulan tepat (365 hari)")
        self.assertEqual(hitung_usia(date(2026, 1, 10), date(2027, 1, 9)), "11 bulan lebih (364 hari)")
        self.assertEqual(hitung_usia(date(2026, 8, 31), date(2027, 3, 1)), "6 bulan lebih (182 hari)")


if __name__ == "__main__":
    unittest.main()
