"""Pengaturan aplikasi. Nilai rahasia dan yang bisa berubah dibaca dari .env."""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

INDEX_NAME = os.getenv("PINECONE_INDEX_NAME", "garansi-elektronik")
NAMESPACE = "garansi"
PDF_DIR = ROOT / os.getenv("PDF_DIR", "Data/garansi")

EMBEDDING_MODEL = "intfloat/multilingual-e5-small"
EMBEDDING_DIM = 384
LLM_MODEL = "openai/gpt-oss-20b"
