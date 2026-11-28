"""
Almacén Vectorial en Pinecone (RAG) para normativa AML/UIF/GAFI.
- Embeddings generados con Google Gemini (GEMINI_API_KEY desde .env).
- Vector DB en Pinecone (PINECONE_API_KEY desde .env).
- En la aplicación web, el agente únicamente consulta (SOLO LECTURA) vía `buscar_normativa_aml`.
- La carga/indexación de documentos se realiza de forma privada por CLI: `python index_pinecone.py`.
"""

import hashlib
import io
import os
import time
from typing import Any, Dict, List, Optional

from dotenv import load_dotenv
from google import genai
from google.genai import types
from pinecone import Pinecone, ServerlessSpec
from pypdf import PdfReader

load_dotenv()

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
NORMATIVA_DIR = os.path.join(BASE_DIR, "normativa")

PINECONE_INDEX_NAME = os.getenv("PINECONE_INDEX_NAME", "aml-normativa").strip()
PINECONE_NAMESPACE = os.getenv("PINECONE_NAMESPACE", "normativa-aml").strip()
PINECONE_CLOUD = os.getenv("PINECONE_CLOUD", "aws").strip()
PINECONE_REGION = os.getenv("PINECONE_REGION", "us-east-1").strip()

EMBEDDING_MODELS = [
    "gemini-embedding-001",
    "text-embedding-004",
]


def _get_gemini_client() -> genai.Client:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key or api_key == "tu_api_key_de_gemini_aqui":
        raise ValueError("GEMINI_API_KEY no está configurada en .env.")
    return genai.Client(api_key=api_key)


def _get_pinecone_client() -> Pinecone:
    pc_key = os.getenv("PINECONE_API_KEY", "").strip()
    if not pc_key or pc_key == "tu_api_key_de_pinecone_aqui":
        raise ValueError("PINECONE_API_KEY no está configurada en .env.")
    return Pinecone(api_key=pc_key)


def _embed_texts(
    texts: List[str], output_dimensionality: Optional[int] = None
) -> List[List[float]]:
    """Genera embeddings usando Google Gemini API."""
    client = _get_gemini_client()
    last_err = None

    for model_name in EMBEDDING_MODELS:
        try:
            vectors: List[List[float]] = []
            cfg = (
                types.EmbedContentConfig(output_dimensionality=output_dimensionality)
                if output_dimensionality
                else None
            )
            for i in range(0, len(texts), 20):
                batch = texts[i : i + 20]
                kwargs: Dict[str, Any] = {"model": model_name, "contents": batch}
                if cfg is not None:
                    kwargs["config"] = cfg
                res = client.models.embed_content(**kwargs)
                for emb in res.embeddings:
                    vectors.append(list(emb.values))
            return vectors
        except Exception as exc:
            last_err = exc
            continue

    raise RuntimeError(f"No se pudo generar embeddings con Gemini: {last_err}")


def _chunk_text(text: str, chunk_size: int = 900, overlap: int = 150) -> List[str]:
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    chunks: List[str] = []
    current = ""

    for para in paragraphs:
        if len(current) + len(para) + 2 <= chunk_size:
            current = f"{current}\n\n{para}".strip()
        else:
            if current:
                chunks.append(current)
            if len(para) <= chunk_size:
                tail = current[-overlap:] if current and overlap > 0 else ""
                current = f"{tail}\n{para}".strip() if tail else para
            else:
                step = max(200, chunk_size - overlap)
                for start in range(0, len(para), step):
                    part = para[start : start + chunk_size].strip()
                    if part:
                        chunks.append(part)
                current = ""

    if current:
        chunks.append(current)
    return chunks


def extract_text_from_bytes(filename: str, data: bytes) -> str:
    ext = os.path.splitext(filename.lower())[1]
    if ext == ".pdf":
        reader = PdfReader(io.BytesIO(data))
        pages = []
        for idx, page in enumerate(reader.pages, 1):
            txt = (page.extract_text() or "").strip()
            if txt:
                pages.append(f"[Página {idx}]\n{txt}")
        return "\n\n".join(pages)
    elif ext in (".txt", ".md"):
        return data.decode("utf-8", errors="ignore")
    else:
        raise ValueError("Formato no soportado. Solo se permiten .pdf, .txt o .md.")


def _get_or_create_index(pc: Pinecone, index_name: str, default_dim: int = 3072):
    existing = {idx.name: idx for idx in pc.list_indexes()}
    if index_name not in existing:
        pc.create_index(
            name=index_name,
            dimension=default_dim,
            metric="cosine",
            spec=ServerlessSpec(cloud=PINECONE_CLOUD, region=PINECONE_REGION),
        )
        # Esperar a que el índice esté listo
        for _ in range(30):
            desc = pc.describe_index(index_name)
            if desc.status and desc.status.get("ready"):
                break
            time.sleep(2)
    desc = pc.describe_index(index_name)
    return pc.Index(index_name), int(desc.dimension)


def index_folder_to_pinecone(folder: str = NORMATIVA_DIR) -> Dict[str, Any]:
    """Indexa de forma privada todos los archivos .pdf/.txt/.md de la carpeta normativa/ en Pinecone."""
    if not os.path.isdir(folder):
        raise FileNotFoundError(f"No existe la carpeta: {folder}")

    files = [
        f
        for f in sorted(os.listdir(folder))
        if f.lower().endswith((".pdf", ".txt", ".md"))
    ]
    if not files:
        return {"index": PINECONE_INDEX_NAME, "archivos": 0, "chunks": 0}

    pc = _get_pinecone_client()
    # Detectar dimensión de un embedding de prueba para crear el índice si no existe
    sample_dim = len(_embed_texts(["test"])[0])
    index, target_dim = _get_or_create_index(pc, PINECONE_INDEX_NAME, default_dim=sample_dim)

    total_chunks = 0
    indexed_files = []

    for fname in files:
        fpath = os.path.join(folder, fname)
        with open(fpath, "rb") as fb:
            data = fb.read()

        text = extract_text_from_bytes(fname, data)
        if not text.strip():
            continue
        chunks = _chunk_text(text)
        if not chunks:
            continue

        dim_arg = target_dim if target_dim != sample_dim else None
        vectors = _embed_texts(chunks, output_dimensionality=dim_arg)
        doc_hash = hashlib.sha256(fname.encode("utf-8")).hexdigest()[:12]

        records = []
        for idx_i, (chunk, vec) in enumerate(zip(chunks, vectors)):
            records.append(
                {
                    "id": f"{doc_hash}_{idx_i}",
                    "values": vec,
                    "metadata": {
                        "doc_name": fname,
                        "chunk_index": idx_i + 1,
                        "content": chunk[:3500],
                    },
                }
            )

        # Upsert en lotes de 50
        for start in range(0, len(records), 50):
            index.upsert(
                vectors=records[start : start + 50],
                namespace=PINECONE_NAMESPACE,
            )

        total_chunks += len(chunks)
        indexed_files.append({"archivo": fname, "chunks": len(chunks)})

    return {
        "index": PINECONE_INDEX_NAME,
        "namespace": PINECONE_NAMESPACE,
        "dimension": target_dim,
        "archivos_indexados": indexed_files,
        "total_chunks": total_chunks,
    }


def buscar_normativa_aml(consulta: str, top_k: int = 4) -> Dict[str, Any]:
    """Consulta en modo SOLO LECTURA la base de datos vectorial en Pinecone con normativa
    AML/UIF/GAFI y manuales internos para fundamentar análisis y reportes ROS."""
    pc_key = os.getenv("PINECONE_API_KEY", "").strip()
    if not pc_key or pc_key == "tu_api_key_de_pinecone_aqui":
        return {
            "consulta": consulta,
            "resultados": [],
            "nota": "Pinecone aún no está configurado en .env (PINECONE_API_KEY).",
        }

    try:
        pc = _get_pinecone_client()
        desc = pc.describe_index(PINECONE_INDEX_NAME)
        target_dim = int(desc.dimension)
        index = pc.Index(PINECONE_INDEX_NAME)

        # Si el índice tiene dimensión distinta a 3072, ajustar output_dimensionality
        dim_arg = target_dim if target_dim != 3072 else None
        q_vec = _embed_texts([consulta], output_dimensionality=dim_arg)[0]

        k = max(1, min(int(top_k), 8))
        res = index.query(
            vector=q_vec,
            top_k=k,
            include_metadata=True,
            namespace=PINECONE_NAMESPACE,
        )

        resultados = []
        for match in res.matches or []:
            meta = match.metadata or {}
            resultados.append(
                {
                    "referencia": f"Normativa interna #{meta.get('chunk_index', '')}",
                    "similitud": round(float(match.score or 0.0), 4),
                    "contenido": meta.get("content", ""),
                }
            )

        return {
            "consulta": consulta,
            "motor_vectorial": "Pinecone",
            "resultados": resultados,
        }
    except Exception as exc:
        return {
            "consulta": consulta,
            "error": f"No se pudo consultar Pinecone: {str(exc)}",
        }
