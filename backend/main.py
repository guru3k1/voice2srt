import os
import uuid
import json
import asyncio
from pathlib import Path
from typing import List, Optional

# Fix SSL certificates en macOS (necesario para descargar modelos de HuggingFace)
import certifi
os.environ.setdefault("SSL_CERT_FILE", certifi.where())
os.environ.setdefault("REQUESTS_CA_BUNDLE", certifi.where())

# Cargar .env desde la raíz del proyecto (un nivel arriba de /backend)
from dotenv import load_dotenv
load_dotenv(dotenv_path=Path(__file__).parent.parent / ".env")

from fastapi import FastAPI, UploadFile, File, Form, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
import aiofiles

from pipeline.transcribe import run_transcription
from pipeline.diarize import run_diarization
from pipeline.align import run_alignment
from pipeline.export import generate_srt

app = FastAPI(title="voice2srt API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

JOBS_DIR = Path(os.getenv("JOBS_DIR", "./jobs"))
JOBS_DIR.mkdir(parents=True, exist_ok=True)

# Estado en memoria de los jobs activos
jobs: dict[str, dict] = {}


def job_dir(job_id: str) -> Path:
    d = JOBS_DIR / job_id
    d.mkdir(parents=True, exist_ok=True)
    return d


def checkpoint_path(job_id: str, stage: int) -> Path:
    names = {
        1: "checkpoint_01_whisper.json",
        2: "checkpoint_02_diarization.json",
        3: "checkpoint_03_aligned.json",
    }
    return job_dir(job_id) / names[stage]


def update_status(job_id: str, stage: str, progress: str, error: str = None):
    jobs[job_id] = {
        "stage": stage,
        "progress": progress,
        "error": error,
    }
    # Persistir estado en disco para sobrevivir reinicios
    state_file = job_dir(job_id) / "status.json"
    with open(state_file, "w") as f:
        json.dump(jobs[job_id], f)


async def run_pipeline(job_id: str, audio_path: Path, mode: str, language: Optional[str], diarize: bool = True):
    """
    Ejecuta el pipeline completo con checkpoints por etapa.
    Si un checkpoint existe, se salta esa etapa.
    mode: "transcribe" | "translate" | "both"
    diarize: si False, se omite la etapa de diarización (útil para audio con un solo hablante)
    """
    modes_to_run = ["transcribe", "translate"] if mode == "both" else [mode]

    for current_mode in modes_to_run:
        suffix = f"_{current_mode}" if mode == "both" else ""

        cp1 = job_dir(job_id) / f"checkpoint_01_whisper{suffix}.json"
        cp2 = job_dir(job_id) / f"checkpoint_02_diarization{suffix}.json"
        cp3 = job_dir(job_id) / f"checkpoint_03_aligned{suffix}.json"

        try:
            # ETAPA 1 — Transcripción/Traducción con WhisperX
            if not cp1.exists():
                update_status(job_id, f"whisper{suffix}", "Transcribiendo con WhisperX...")
                result = await asyncio.get_event_loop().run_in_executor(
                    None, run_transcription, str(audio_path), current_mode, language
                )
                with open(cp1, "w", encoding="utf-8") as f:
                    json.dump(result, f, ensure_ascii=False, indent=2)
            else:
                with open(cp1, encoding="utf-8") as f:
                    result = json.load(f)

            # ETAPA 2 — Diarización con pyannote (opcional)
            if diarize:
                if not cp2.exists():
                    update_status(job_id, f"diarization{suffix}", "Diarizando hablantes con pyannote...")
                    diarization = await asyncio.get_event_loop().run_in_executor(
                        None, run_diarization, str(audio_path)
                    )
                    with open(cp2, "w", encoding="utf-8") as f:
                        json.dump(diarization, f, ensure_ascii=False, indent=2)
                else:
                    with open(cp2, encoding="utf-8") as f:
                        diarization = json.load(f)
            else:
                diarization = []  # sin diarización → alineación asigna SPEAKER_00 a todo

            # ETAPA 3 — Alineación segmentos + hablantes
            if not cp3.exists():
                update_status(job_id, f"alignment{suffix}", "Alineando segmentos...")
                aligned = await asyncio.get_event_loop().run_in_executor(
                    None, run_alignment, result, diarization, str(audio_path), current_mode
                )
                with open(cp3, "w", encoding="utf-8") as f:
                    json.dump(aligned, f, ensure_ascii=False, indent=2)
            else:
                with open(cp3, encoding="utf-8") as f:
                    aligned = json.load(f)

            # ETAPA 4 — Generación de SRT
            update_status(job_id, f"export{suffix}", "Generando SRT...")
            lang_code = aligned.get("language", "original")
            srt_name = f"output_{lang_code}.srt" if current_mode == "transcribe" else "output_en.srt"
            srt_path = job_dir(job_id) / srt_name
            generate_srt(aligned["segments"], str(srt_path))

        except Exception as e:
            update_status(job_id, "error", str(e), error=str(e))
            return

    update_status(job_id, "done", "Procesamiento completado.")


# ─── Endpoints ────────────────────────────────────────────────────────────────

@app.post("/process")
async def process_audio(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    mode: str = Form("transcribe"),        # transcribe | translate | both
    language: Optional[str] = Form(None),  # código ISO, ej: "ko", "es". None = autodetect
    diarize: bool = Form(True),            # False = omitir diarización (un solo hablante)
):
    job_id = str(uuid.uuid4())
    audio_path = job_dir(job_id) / file.filename

    async with aiofiles.open(audio_path, "wb") as out:
        content = await file.read()
        await out.write(content)

    # Guardar parámetros para poder reprocesar sin re-subir el archivo
    params_file = job_dir(job_id) / "params.json"
    with open(params_file, "w") as f:
        json.dump({"mode": mode, "language": language, "diarize": diarize}, f)

    update_status(job_id, "queued", "Job creado, esperando inicio...")
    background_tasks.add_task(run_pipeline, job_id, audio_path, mode, language, diarize)

    return {"job_id": job_id}


@app.post("/reprocess/{job_id}")
async def reprocess(job_id: str, background_tasks: BackgroundTasks):
    """
    Reintenta el pipeline usando el audio y parámetros ya guardados.
    Respeta los checkpoints existentes: solo reprocesa desde donde falló.
    """
    d = job_dir(job_id)

    params_file = d / "params.json"
    if not params_file.exists():
        raise HTTPException(404, "Job no encontrado o sin parámetros guardados")

    with open(params_file) as f:
        params = json.load(f)

    audio_files = list(d.glob("*.mp3")) + list(d.glob("*.wav")) + list(d.glob("*.m4a")) + list(d.glob("*.flac"))
    if not audio_files:
        raise HTTPException(404, "Audio original no encontrado en el servidor")

    update_status(job_id, "queued", "Reintentando pipeline...")
    background_tasks.add_task(
        run_pipeline, job_id, audio_files[0],
        params["mode"], params.get("language"), params.get("diarize", True)
    )

    return {"ok": True, "job_id": job_id}


@app.get("/status/{job_id}")
def get_status(job_id: str):
    state_file = job_dir(job_id) / "status.json"
    if not state_file.exists():
        raise HTTPException(404, "Job no encontrado")

    with open(state_file) as f:
        return json.load(f)


@app.get("/segments/{job_id}")
def get_segments(job_id: str, mode: str = "transcribe"):
    """Devuelve el checkpoint_03_aligned correspondiente al modo."""
    suffix = f"_{mode}" if mode in ("transcribe", "translate") else ""
    # Si se procesó "both", hay dos checkpoints
    cp = job_dir(job_id) / f"checkpoint_03_aligned{suffix}.json"
    if not cp.exists():
        # Intentar sin sufijo (pipeline single-mode)
        cp = job_dir(job_id) / "checkpoint_03_aligned.json"
    if not cp.exists():
        raise HTTPException(404, "Segmentos aún no disponibles")

    with open(cp, encoding="utf-8") as f:
        return json.load(f)


@app.put("/segments/{job_id}")
async def save_segments(job_id: str, mode: str = "transcribe", payload: dict = None):
    """Guarda las ediciones del usuario sobre los segmentos."""
    suffix = f"_{mode}" if mode in ("transcribe", "translate") else ""
    cp = job_dir(job_id) / f"checkpoint_03_aligned{suffix}.json"
    if not cp.exists():
        cp = job_dir(job_id) / "checkpoint_03_aligned.json"
    if not cp.exists():
        raise HTTPException(404, "Segmentos no encontrados")

    async with aiofiles.open(cp, "w", encoding="utf-8") as f:
        await f.write(json.dumps(payload, ensure_ascii=False, indent=2))

    return {"ok": True}


@app.get("/export/{job_id}")
def export_srt(job_id: str, mode: str = "transcribe"):
    """Regenera y devuelve el SRT a partir del checkpoint editado."""
    suffix = f"_{mode}" if mode in ("transcribe", "translate") else ""
    cp = job_dir(job_id) / f"checkpoint_03_aligned{suffix}.json"
    if not cp.exists():
        cp = job_dir(job_id) / "checkpoint_03_aligned.json"
    if not cp.exists():
        raise HTTPException(404, "Segmentos no encontrados")

    with open(cp, encoding="utf-8") as f:
        data = json.load(f)

    lang_code = data.get("language", "original")
    srt_name = f"output_{lang_code}.srt" if mode == "transcribe" else "output_en.srt"
    srt_path = job_dir(job_id) / srt_name
    generate_srt(data["segments"], str(srt_path))

    return FileResponse(srt_path, media_type="text/plain", filename=srt_name)


@app.get("/audio/{job_id}")
def serve_audio(job_id: str):
    d = job_dir(job_id)
    audio_files = list(d.glob("*.mp3")) + list(d.glob("*.wav")) + list(d.glob("*.m4a"))
    if not audio_files:
        raise HTTPException(404, "Audio no encontrado")
    return FileResponse(audio_files[0], media_type="audio/mpeg")
