"""Simpan dokumen garansi ke Pinecone. Jalankan sekali, lalu ulangi setiap PDF berubah.

python ingest.py --cek   hanya cek pembacaan PDF, tanpa upload
python ingest.py         buat index dan upload
"""
import sys
from collections import Counter

from src.config import INDEX_NAME
from src.documents import load_chunks
from src.vector_store import upload_chunks

chunks = load_chunks()
for dokumen, jumlah in Counter(c.metadata["dokumen"] for c in chunks).items():
    print(f"{dokumen}: {jumlah} bagian")

if "--cek" not in sys.argv:
    print(f"Mengunggah {len(chunks)} bagian ke index '{INDEX_NAME}'...")
    upload_chunks(chunks)
    print("Selesai.")
