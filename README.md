# Asisten Garansi Toko Elektra

Chatbot berbasis RAG untuk mengecek garansi barang elektronik. Pelanggan mengisi **barang, tanggal beli, dan keluhan**, lalu tahu apakah kerusakannya kemungkinan ditanggung, alasannya, dan pasal yang menjadi dasarnya.

![Tampilan aplikasi](docs/tampilan.png)

## Arsitektur

![Arsitektur: pelanggan mengisi barang, tanggal beli, dan keluhan di halaman web. FastAPI menerimanya, sistem mencari aturan di Pinecone, menghitung garansi, meminta penilaian LLM di Groq, dan memeriksa jawabannya sebelum hasilnya tampil di halaman web. Aturan berasal dari PDF yang disimpan sebagai vektor.](docs/arsitektur.png)

1. **Cari aturan.** Lima bagian dokumen yang paling mirip diambil dari Pinecone. Pasal masa garansi selalu disertakan.
2. **Hitung garansi.** Kode Python menghitung masa garansi unit, baterai, dan aksesori.
3. **Nilai keluhan.** LLM mencocokkan keluhan dengan aturan dan hasil hitungan.
4. **Periksa jawaban.** Kode mengoreksi status yang bertentangan dengan masa garansi atau tidak punya dasar.

**Teknologi:** FastAPI, LangChain, Pinecone, Groq (`gpt-oss-20b`), Sentence Transformers (`multilingual-e5-small`).

## Evaluasi

Sistem ini dibandingkan dengan RAG biasa, yaitu versi tanpa pasal wajib, hitungan garansi, dan pemeriksaan jawaban. Contoh keluhan yang diuji:

| Keluhan | Umur barang | RAG biasa | Sistem ini | Alasan |
|---|---|---|---|---|
| Baterai HP menggembung. | 2 bulan | ✅ Ditanggung | ✅ Ditanggung | Garansi baterai 6 bulan, masih berlaku |
| Baterai HP menggembung. | 8 bulan | ✅ Tidak ditanggung | ✅ Tidak ditanggung | Garansi baterai 6 bulan, sudah lewat |
| Layar HP retak karena jatuh dari meja. | 1 bulan | ✅ Tidak ditanggung | ✅ Tidak ditanggung | Rusak karena jatuh |
| Charger bawaan laptop mati, padahal laptopnya normal. | 7 bulan | ❌ Perlu dicek | ✅ Tidak ditanggung | Garansi charger 6 bulan, sudah lewat |
| Kabel charger bawaan HP tidak bisa dipakai lagi, padahal tidak rusak fisik. | 5,5 bulan | ❌ Perlu dicek | ✅ Ditanggung | Garansi charger 6 bulan, masih berlaku |

| Hasil | RAG biasa | Sistem ini |
|---|---|---|
| Jawaban tepat, dari 26 kasus buatan sendiri | 24 | 26 |
| Pasal yang dibutuhkan terbaca LLM, dari 32 kasus | 14 | 23 |

**Pelajarannya:** RAG biasa meleset pada keluhan charger karena aturan garansinya tidak ikut ditemukan, jadi LLM tidak pernah membacanya. Kalau jawaban AI meleset, cek dulu aturan apa yang dibacanya.

Data lengkap ada di [evaluation/](evaluation/).

## Menjalankan

Butuh Python 3.11 serta API key [Pinecone](https://app.pinecone.io) dan [Groq](https://console.groq.com). Perintah untuk PowerShell:

```powershell
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env    # lalu isi kedua API key

.\venv\Scripts\python.exe ingest.py                      # unggah dokumen, ulangi jika PDF berubah
.\venv\Scripts\python.exe -m uvicorn app:app --reload    # buka http://localhost:8000
```

Tes dan evaluasi:

```powershell
.\venv\Scripts\python.exe -m unittest          # tanpa internet
.\venv\Scripts\python.exe -m evaluation.run    # memakai kuota Groq
```

## Batasan

- Setiap pesan dinilai terpisah. Percakapan sebelumnya tidak diingat.
- Hasilnya perkiraan awal. Kepastiannya menunggu pemeriksaan teknisi.
- Belum ada pembatasan permintaan per pengguna, jadi belum siap dipasang untuk publik.

Toko Elektra dan aturan garansinya fiktif, dibuat untuk proyek ini.
