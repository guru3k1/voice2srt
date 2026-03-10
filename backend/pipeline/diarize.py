"""
Etapa 2 — Diarización de hablantes con pyannote.audio.

Requiere HF_TOKEN en las variables de entorno y haber aceptado los
términos del modelo en: https://huggingface.co/pyannote/speaker-diarization-3.1

Nota: el audio se precarga con torchaudio para evitar el error
'AudioDecoder not defined' causado por incompatibilidad de torchcodec
con FFmpeg 8 / torch 2.8.
"""

import os
import subprocess
import tempfile
import numpy as np
import soundfile as sf
from pyannote.audio import Pipeline
import torch


def _to_wav(audio_path: str) -> tuple[str, bool]:
    """
    Convierte cualquier formato de audio a WAV mono 16kHz usando ffmpeg.
    Retorna (ruta_wav, es_temporal).
    Si ya es WAV, lo retorna directamente sin convertir.
    """
    if audio_path.lower().endswith(".wav"):
        return audio_path, False

    tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    tmp_path = tmp.name
    tmp.close()

    subprocess.run(
        ["ffmpeg", "-i", audio_path, "-ac", "1", "-ar", "16000", "-y", tmp_path],
        check=True,
        capture_output=True,
    )
    return tmp_path, True


def get_device() -> str:
    if torch.cuda.is_available():
        return "cuda"
    elif torch.backends.mps.is_available():
        return "mps"
    return "cpu"


def run_diarization(audio_path: str, max_speakers: int = 8) -> list[dict]:
    """
    Ejecuta la diarización sobre el archivo de audio.

    Args:
        audio_path: ruta al archivo de audio
        max_speakers: número máximo de hablantes esperados (default: 8)

    Returns:
        Lista de dicts con claves: start, end, speaker
        Ej: [{"start": 0.5, "end": 3.2, "speaker": "SPEAKER_00"}, ...]
    """
    hf_token = os.getenv("HF_TOKEN")
    if not hf_token:
        raise RuntimeError(
            "HF_TOKEN no encontrado. Configuralo en el archivo .env. "
            "Obtenerlo en: https://huggingface.co/settings/tokens"
        )

    device = get_device()
    torch_device = torch.device(device)

    print(f"[diarize] device={device}, max_speakers={max_speakers}")

    pipeline = Pipeline.from_pretrained(
        "pyannote/speaker-diarization-3.1",
        token=hf_token,
    )
    pipeline.to(torch_device)

    # Convertir a WAV mono 16kHz (soundfile no soporta m4a/mp3 directamente)
    # luego cargar como tensor para evitar el error AudioDecoder de torchcodec
    wav_path, is_tmp = _to_wav(audio_path)
    try:
        # soundfile lee WAV directo sin depender de backends de torchaudio
        data, sample_rate = sf.read(wav_path, dtype="float32")
        # data shape: (samples,) mono o (samples, channels) multi
        if data.ndim == 1:
            waveform = torch.from_numpy(data).unsqueeze(0)  # (1, samples)
        else:
            waveform = torch.from_numpy(data.T)  # (channels, samples)

        audio_input = {"waveform": waveform, "sample_rate": sample_rate}
        result = pipeline(
            audio_input,
            max_speakers=max_speakers,
        )
    finally:
        if is_tmp:
            os.remove(wav_path)

    # pyannote 4.x devuelve DiarizeOutput con .speaker_diarization
    # pyannote 3.x devuelve Annotation directamente
    diarization = getattr(result, "speaker_diarization", result)

    segments = []
    for turn, _, speaker in diarization.itertracks(yield_label=True):
        segments.append({
            "start": round(turn.start, 3),
            "end": round(turn.end, 3),
            "speaker": speaker,
        })

    print(f"[diarize] {len(segments)} segmentos de hablantes detectados")
    speakers_found = sorted(set(s["speaker"] for s in segments))
    print(f"[diarize] hablantes: {speakers_found}")

    return segments
