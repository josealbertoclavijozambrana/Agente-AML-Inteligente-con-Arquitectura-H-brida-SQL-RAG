"""
Servidor FastAPI para el Prototipo de Agente AML con Gemini API.
- La GEMINI_API_KEY se carga EXCLUSIVAMENTE desde .env / entorno del servidor.
- Base de datos estrictamente en modo SOLO LECTURA.
- Incluye endpoint de exportación a PDF (/api/export-pdf).
Ejecutar con: uvicorn app:app --reload --port 8000
"""

import datetime
import os
from typing import List, Optional

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from aml_agent import DEFAULT_MODEL, agent_manager, sanitize_output
from aml_tools import DB_FILE, detectar_alertas_aml, resumen_general_aml
from pdf_exporter import generate_aml_pdf

load_dotenv()

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")

app = FastAPI(title="Prototipo Agente AML - Gemini (Seguro)", version="1.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

if os.path.isdir(STATIC_DIR):
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


class ChatRequest(BaseModel):
    message: str
    session_id: str = "default"
    model: Optional[str] = None


class ResetRequest(BaseModel):
    session_id: str = "default"


class ExportPDFRequest(BaseModel):
    title: str = "INFORME DE CUMPLIMIENTO AML / CFT"
    content: str
    tools_used: Optional[List[str]] = None


@app.get("/")
def serve_index():
    return FileResponse(os.path.join(STATIC_DIR, "index.html"))


@app.get("/api/health")
def health():
    env_key = os.getenv("GEMINI_API_KEY", "").strip()
    has_env_key = bool(env_key and env_key != "tu_api_key_de_gemini_aqui")
    return {
        "status": "ok",
        "db_ready": os.path.exists(DB_FILE),
        "read_only_mode": True,
        "api_key_configured": has_env_key,
        "default_model": DEFAULT_MODEL,
    }


@app.get("/api/dashboard")
def get_dashboard():
    try:
        resumen = resumen_general_aml()
        alertas = detectar_alertas_aml(tipo_alerta="multiples_codigos", limite=5)
        return {
            "resumen": resumen,
            "multiples_codigos": alertas.get("multiples_codigos_cliente", []),
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/api/chat")
def chat_endpoint(req: ChatRequest):
    if not req.message.strip():
        raise HTTPException(status_code=400, detail="El mensaje no puede estar vacío.")
    try:
        result = agent_manager.chat(
            message=req.message,
            session_id=req.session_id,
            model=req.model,
        )
        return result
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as exc:
        secret = os.getenv("GEMINI_API_KEY", "")
        safe_msg = sanitize_output(str(exc), secret)
        raise HTTPException(status_code=500, detail=f"Error al consultar Gemini: {safe_msg}")


@app.post("/api/export-pdf")
def export_pdf_endpoint(req: ExportPDFRequest):
    if not req.content.strip():
        raise HTTPException(status_code=400, detail="No hay contenido para exportar a PDF.")
    try:
        secret = os.getenv("GEMINI_API_KEY", "")
        safe_content = sanitize_output(req.content, secret)
        pdf_bytes = generate_aml_pdf(
            markdown_content=safe_content,
            title=req.title,
            tools_used=req.tools_used,
        )
        stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"informe_aml_{stamp}.pdf"
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Error generando PDF: {str(exc)}")


@app.post("/api/reset")
def reset_endpoint(req: ResetRequest):
    agent_manager.reset_session(req.session_id)
    return {"status": "reset_ok", "session_id": req.session_id}
