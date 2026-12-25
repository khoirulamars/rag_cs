"""Embedding dan penyimpanan dokumen di Pinecone."""
import os

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_pinecone import PineconeVectorStore
from pinecone import Pinecone, ServerlessSpec
from sentence_transformers import SentenceTransformer

from src.config import EMBEDDING_DIM, EMBEDDING_MODEL, INDEX_NAME, NAMESPACE


class E5Embeddings(Embeddings):
    """Model E5 membutuhkan awalan "passage: " untuk dokumen dan "query: " untuk pertanyaan."""

    def __init__(self):
        self.model = SentenceTransformer(EMBEDDING_MODEL)

    def embed_documents(self, texts):
        return self.model.encode([f"passage: {t}" for t in texts], normalize_embeddings=True).tolist()

    def embed_query(self, text):
        return self.model.encode(f"query: {text}", normalize_embeddings=True).tolist()


def connect() -> PineconeVectorStore:
    pc = Pinecone(api_key=os.environ["PINECONE_API_KEY"])
    if not pc.has_index(INDEX_NAME):
        raise RuntimeError(f"Index '{INDEX_NAME}' belum ada. Jalankan dulu: python ingest.py")
    return PineconeVectorStore(index=pc.Index(INDEX_NAME), embedding=E5Embeddings(), namespace=NAMESPACE)


def upload_chunks(chunks: list[Document]) -> None:
    """Buat index jika belum ada, lalu simpan semua bagian. Aman dijalankan ulang."""
    pc = Pinecone(api_key=os.environ["PINECONE_API_KEY"])
    if not pc.has_index(INDEX_NAME):
        pc.create_index(
            name=INDEX_NAME,
            dimension=EMBEDDING_DIM,
            metric="cosine",
            spec=ServerlessSpec(cloud="aws", region="us-east-1"),
        )
    ids = [c.id for c in chunks]
    store = connect()
    store.add_documents(chunks, ids=ids)

    # Hapus bagian yang sudah tidak ada di PDF, hanya di namespace project ini.
    index = store.index
    lama = [i for page in index.list(namespace=NAMESPACE) for i in page if i not in set(ids)]
    if lama:
        index.delete(ids=lama, namespace=NAMESPACE)
