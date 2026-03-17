"""
Etapa 3 — Alineación de segmentos de transcripción con hablantes.

Combina los segmentos de WhisperX (con texto y timestamps) con los
segmentos de diarización de pyannote, asignando el hablante correcto
a cada segmento de texto por solapamiento temporal.
"""

import os
from pathlib import Path


def _find_speaker(seg_start: float, seg_end: float, diarization: list[dict]) -> str:
    """
    Asigna el hablante cuyo segmento de diarización tenga mayor solapamiento
    con el segmento de texto dado. Si no hay diarización, retorna SPEAKER_00.
    """
    if not diarization:
        return "SPEAKER_00"

    best_speaker = "SPEAKER_UNKNOWN"
    best_overlap = 0.0

    for d in diarization:
        overlap_start = max(seg_start, d["start"])
        overlap_end = min(seg_end, d["end"])
        overlap = max(0.0, overlap_end - overlap_start)

        if overlap > best_overlap:
            best_overlap = overlap
            best_speaker = d["speaker"]

    return best_speaker


def run_alignment(
    whisper_result: dict,
    diarization: list[dict],
    audio_path: str,
    mode: str,
) -> dict:
    """
    Genera el checkpoint_03_aligned con segmentos enriquecidos.

    Args:
        whisper_result: output del checkpoint_01 (language + segments)
        diarization: output del checkpoint_02 (lista start/end/speaker)
        audio_path: ruta al audio (para metadatos)
        mode: "transcribe" | "translate"

    Returns:
        dict compatible con el formato definido en CLAUDE.md
    """
    raw_segments = whisper_result.get("segments", [])
    language = whisper_result.get("language", "unknown")

    # Calcular duración total del audio desde el último segmento
    duration = 0.0
    if raw_segments:
        duration = raw_segments[-1].get("end", 0.0)

    aligned_segments = []
    for idx, seg in enumerate(raw_segments):
        start = seg.get("start", 0.0)
        end = seg.get("end", 0.0)
        text = seg.get("text", "").strip()

        if not text:
            continue

        speaker = _find_speaker(start, end, diarization)

        aligned_segments.append({
            "id": idx + 1,
            "start": round(start, 3),
            "end": round(end, 3),
            "duration": round(end - start, 3),
            "speaker": speaker,
            "text": text,
        })

    print(f"[align] {len(aligned_segments)} segmentos alineados")

    return {
        "audio_file": Path(audio_path).name,
        "language": language,
        "mode": mode,
        "duration": round(duration, 3),
        "segments": aligned_segments,
    }
