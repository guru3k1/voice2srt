"""
Etapa 1 — Transcripción / Traducción con WhisperX.

Detecta automáticamente el device disponible y selecciona el modelo
apropiado según la VRAM/RAM disponible.

Los modelos se mantienen en memoria entre requests para evitar
recargar desde disco (~30s) o re-descargar (~360MB).
"""

import torch
import whisperx

# --------------- Caché de modelos en memoria ---------------
_whisper_model = None
_whisper_model_key = None  # (model_name, device, compute_type)

_align_model = None
_align_metadata = None
_align_model_key = None  # (language, device)


def _get_whisper_model(model_name: str, device: str, compute_type: str, language: str = None):
    """Retorna el modelo WhisperX, reutilizándolo si la config no cambió."""
    global _whisper_model, _whisper_model_key
    key = (model_name, device, compute_type)
    if _whisper_model_key != key:
        print(f"[transcribe] cargando modelo {model_name} (primera vez o config cambió)")
        _whisper_model = whisperx.load_model(
            model_name,
            device,
            compute_type=compute_type,
            language=language,
        )
        _whisper_model_key = key
    else:
        print(f"[transcribe] reutilizando modelo {model_name} desde caché")
    return _whisper_model


def _get_align_model(language: str, device: str):
    """Retorna el modelo de alineación, reutilizándolo si el idioma no cambió."""
    global _align_model, _align_metadata, _align_model_key
    key = (language, device)
    if _align_model_key != key:
        print(f"[transcribe] cargando modelo de alineación para '{language}'")
        _align_model, _align_metadata = whisperx.load_align_model(
            language_code=language,
            device=device,
        )
        _align_model_key = key
    else:
        print(f"[transcribe] reutilizando modelo de alineación para '{language}' desde caché")
    return _align_model, _align_metadata


# --------------- Detección de hardware ---------------

def get_device() -> str:
    if torch.cuda.is_available():
        return "cuda"
    elif torch.backends.mps.is_available():
        return "mps"
    return "cpu"


def get_model_config(device: str) -> tuple[str, str]:
    """
    Retorna (model_name, compute_type) según hardware disponible.
    """
    if device == "cuda":
        vram_gb = torch.cuda.get_device_properties(0).total_memory / 1e9
        if vram_gb >= 8:
            return "large-v3", "float16"
        elif vram_gb >= 4:
            return "large-v3", "int8"
        elif vram_gb >= 2:
            return "medium", "int8"
        else:
            return "small", "int8"
    elif device == "mps":
        # ctranslate2 (faster-whisper) corre en CPU aunque el device sea MPS.
        # float16 no está soportado en CPU — usar int8.
        ram_gb = _get_mac_ram_gb()
        if ram_gb >= 16:
            return "large-v3", "int8"
        elif ram_gb >= 8:
            return "medium", "int8"
        else:
            return "small", "int8"
    else:
        return "small", "int8"


def _get_mac_ram_gb() -> float:
    try:
        import subprocess
        result = subprocess.run(
            ["sysctl", "-n", "hw.memsize"],
            capture_output=True, text=True
        )
        return int(result.stdout.strip()) / 1e9
    except Exception:
        return 8.0  # fallback conservador


# --------------- Pipeline de transcripción ---------------

def run_transcription(audio_path: str, mode: str, language: str = None) -> dict:
    """
    Ejecuta WhisperX sobre el audio.

    Args:
        audio_path: ruta al archivo de audio
        mode: "transcribe" (idioma original) | "translate" (forzar inglés)
        language: código ISO del idioma (ej: "ko"). None = autodetección.

    Returns:
        dict con claves: language, segments (lista de dicts con start/end/text/words)
    """
    device = get_device()
    model_name, compute_type = get_model_config(device)

    # WhisperX no soporta MPS directamente — fallback a CPU
    whisper_device = device if device != "mps" else "cpu"

    print(f"[transcribe] device={device}, model={model_name}, compute_type={compute_type}, mode={mode}")

    model = _get_whisper_model(model_name, whisper_device, compute_type, language)

    audio = whisperx.load_audio(audio_path)

    result = model.transcribe(
        audio,
        batch_size=8 if device == "cuda" else 4,
        task=mode,  # "transcribe" o "translate"
    )

    detected_language = result.get("language", language or "unknown")
    print(f"[transcribe] idioma detectado: {detected_language}")

    # Alineación a nivel de palabra (mejora timestamps)
    align_language = "en" if mode == "translate" else detected_language

    try:
        align_model, metadata = _get_align_model(align_language, whisper_device)
        result = whisperx.align(
            result["segments"],
            align_model,
            metadata,
            audio,
            whisper_device,
            return_char_alignments=False,
        )
    except Exception as e:
        print(f"[transcribe] advertencia: alineación de palabras falló ({e}), usando timestamps de segmento")

    return {
        "language": detected_language if mode == "transcribe" else "en",
        "mode": mode,
        "segments": result.get("segments", []),
    }
