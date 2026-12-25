"""API dan halaman web."""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from src.assessor import ClaimAssessor
from src.config import ROOT
from src.schemas import QueryRequest, QueryResponse
from src.vector_store import connect

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.assessor = ClaimAssessor(connect())
    logger.info("Asisten siap")
    yield


app = FastAPI(title="Asisten CS Klaim Garansi", version="1.0.0", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(ROOT / "template" / "chat.html")


@app.post("/query", response_model=QueryResponse)
def query(request: QueryRequest):
    try:
        return app.state.assessor.nilai(request.produk, request.keluhan, request.tanggal_beli)
    except Exception:
        logger.exception("Gagal memproses klaim")
        raise HTTPException(status_code=500, detail="Klaim gagal diproses. Coba lagi.")


@app.get("/health")
def health():
    return {"status": "healthy"}
