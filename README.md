# Asisten CS Klaim Garansi

Asisten berbasis RAG yang membantu agen CS toko elektronik menilai klaim garansi HP, laptop, dan TV. Agen memasukkan keluhan pelanggan, lalu mendapat status awal, alasan, pasal yang menjadi dasarnya, dan balasan yang siap dikirim.

![Tampilan aplikasi](docs/tampilan.png)

## Masalah yang diselesaikan

RAG biasa bisa memberi jawaban garansi yang terdengar yakin tetapi salah. Dalam [evaluasi](#evaluasi) proyek ini, klaim kabel charger yang masih bergaransi justru dinilai tidak ditanggung. Di sini LLM hanya memahami keluhan dan mencocokkannya dengan aturan. Hal yang bisa dihitung atau diperiksa dengan pasti dikerjakan oleh kode:

- **Masa garansi dihitung kode.** Lamanya dibaca dari pasal di PDF. Baterai dan aksesori punya masa garansi sendiri.
- **Setiap penilaian harus punya dasar.** Kode pasal yang tidak ada di dokumen dibuang. Jika tidak ada sumber yang tersisa, status menjadi "Perlu dicek".
- **Peringatan keselamatan tidak bergantung pada LLM.** Balasan untuk baterai menggembung selalu meminta pelanggan berhenti memakai perangkatnya.
- **Keputusan akhir tetap di manusia.** Hasilnya penilaian awal untuk agen CS dan teknisi.

## Arsitektur

![Arsitektur: agen CS mengisi klaim di halaman web, FastAPI menerimanya, sistem mencari aturan di Pinecone, menghitung garansi, meminta penilaian LLM di Groq, dan memeriksa jawabannya sebelum hasilnya tampil kembali di halaman web. Aturan berasal dari PDF yang disimpan sebagai vektor.](docs/arsitektur.png)

**Saat agen CS mengirim klaim**

1. **Mengisi klaim.** Agen memilih produk, mengisi tanggal beli, dan menulis keluhan di halaman web. FastAPI memeriksa isiannya.
2. **Mencari aturan.** Lima bagian yang paling mirip dengan keluhan diambil dari Pinecone sesuai produknya. Pasal masa garansi selalu disertakan, walaupun keluhan tidak menyebutnya.
3. **Menghitung garansi.** Kode Python menentukan apakah garansi unit, baterai, dan aksesori masih berlaku.
4. **Menilai dengan LLM.** LangChain merangkai aturan, hitungan, dan keluhan menjadi prompt, lalu meminta jawaban terstruktur dari `gpt-oss-20b` di Groq.
5. **Memeriksa jawaban.** Pengaman mengoreksi status yang bertentangan dengan masa garansi atau tidak punya dasar.
6. **Menampilkan hasil.** Agen melihat status, garis waktu garansi, pasal yang dipakai, dan balasan yang bisa disalin untuk pelanggan.

**Saat menyiapkan aturan**

Tiga PDF dipotong menjadi 74 bagian, satu bagian per pasal, sehingga setiap jawaban bisa merujuk ke kode pasalnya. Tiap bagian diubah menjadi vektor dan disimpan di Pinecone bersama kategori produknya.

### Pengaman

| Pengaman | Yang dilakukan |
|---|---|
| "Ditanggung", tetapi garansi sudah habis | Menjadi "Kemungkinan tidak ditanggung" dengan pasal masa garansi |
| "Ditanggung", tetapi tanggal beli tidak diketahui | Menjadi "Perlu dicek", lalu balasan meminta tanggal atau nota |
| "Tidak ditanggung" tanpa pasal pendukung | Menjadi "Perlu dicek" |
| Garansi habis, tetapi barang baru diperbaiki | Menjadi "Perlu dicek", karena hasil perbaikan bisa dijamin 30 hari |

Jika status diubah, kartu hasil menampilkan keterangan bahwa jawaban AI telah dikoreksi.

## Evaluasi

Diuji dengan 32 kasus buatan sendiri, memakai Pinecone dan Groq asli. Jawaban yang diharapkan disusun dari pasal kebijakan garansi.

| Sistem | Sesuai harapan |
|---|---|
| RAG biasa: 5 bagian termirip, LLM menyimpulkan sendiri masa garansinya | 28 dari 32 |
| Ditambah pasal wajib dan masa garansi yang dihitung kode | 31 dari 32 |
| Ditambah pengaman (sistem lengkap) | 31 dari 32 |

- **Peningkatannya berasal dari hitungan masa garansi oleh kode**, terutama untuk charger dan kabel yang masa garansinya berbeda dari unit utama.
- **Pengaman tidak mengubah satu pun hasil pada 32 kasus ini.** Fungsinya mencegah kesalahan yang jarang terjadi, dan perilakunya diuji terpisah di `tests/`.
- **Satu kasus belum sesuai:** laptop penuh virus setelah instal Windows bajakan (L12). Pasal KG-4.5 tidak dikutip, sehingga statusnya "Perlu dicek", bukan "Kemungkinan tidak ditanggung".

Jumlah kasusnya masih kecil, jadi angka ini menunjukkan arah perbaikan, bukan akurasi di lapangan. Kasus dan hasil lengkapnya ada di [`evaluation/`](evaluation/).

## Teknologi

FastAPI, LangChain, Pinecone, Groq (`gpt-oss-20b`), Sentence Transformers (`multilingual-e5-small`), serta HTML, CSS, dan JavaScript tanpa framework.

## Menjalankan

Kebutuhan: Python 3.11, API key [Pinecone](https://app.pinecone.io), dan API key [Groq](https://console.groq.com). Perintah di bawah untuk PowerShell.

```powershell
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env    # lalu isi kedua API key

.\venv\Scripts\python.exe ingest.py                      # unggah dokumen ke Pinecone
.\venv\Scripts\python.exe -m uvicorn app:app --reload    # jalankan aplikasi
```

Buka http://localhost:8000. Dokumentasi API tersedia di http://localhost:8000/docs.

`ingest.py` cukup dijalankan sekali, lalu diulang setiap kali PDF berubah. Untuk mengecek PDF tanpa mengunggah, jalankan `ingest.py --cek`.

## Tes

```powershell
.\venv\Scripts\python.exe -m unittest         # aturan dan pengaman, tanpa internet
.\venv\Scripts\python.exe -m evaluation.run   # evaluasi dengan Pinecone dan Groq asli
```

## Struktur

```
app.py                  API dan halaman web
ingest.py               Unggah dokumen ke Pinecone
src/
  config.py             Pengaturan dari .env
  schemas.py            Bentuk data API dan jawaban LLM
  documents.py          Baca PDF dan potong per pasal
  vector_store.py       Embedding dan Pinecone
  warranty.py           Hitungan masa garansi
  prompt.py             Instruksi untuk LLM
  guardrails.py         Pemeriksaan jawaban LLM
  assessor.py           Alur penilaian dari awal sampai akhir
template/, static/      Halaman web
tests/                  Tes otomatis
evaluation/             Kasus uji, skrip, dan hasil evaluasi
Data/garansi/           Dokumen sumber
```

## Mengganti dokumen

Setiap bagian PDF diawali kode, judul, dan kategori:

```
[KG-4.2] Pengecualian garansi: cairan dan kelembapan
Kategori: semua
Isi aturan...
```

Awalan kode: `KG` (kebijakan), `FAQ`, atau `PP` (panduan produk). Kategori: `hp`, `laptop`, `tv`, atau `semua`. Jika nomor pasal masa garansi berubah, sesuaikan `PASAL_KOMPONEN` di `src/warranty.py`.

## Batasan

- Setiap pesan dinilai sebagai klaim terpisah. Percakapan sebelumnya tidak diingat.
- Paket gratis Groq membatasi jumlah token per menit. Jika batasnya tercapai, aplikasi menunggu lalu mencoba lagi.
- Belum ada login, jadi aplikasi ini belum untuk dipasang di internet publik.

Toko Elektra beserta seluruh aturan garansinya fiktif dan dibuat untuk proyek ini.
