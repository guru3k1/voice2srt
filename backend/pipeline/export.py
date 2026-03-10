"""
Etapa 4 — Generación del archivo SRT.

Formato de los bloques:
    1
    00:00:00,820 --> 00:00:04,100
    [SPEAKER_00]: 안녕하세요, 오늘 회의를 시작하겠습니다

El hablante se incluye en el texto para máxima compatibilidad con players.
"""


def _format_timestamp(seconds: float) -> str:
    """Convierte segundos a formato SRT: HH:MM:SS,mmm"""
    total_ms = int(round(seconds * 1000))
    ms = total_ms % 1000
    total_s = total_ms // 1000
    s = total_s % 60
    total_m = total_s // 60
    m = total_m % 60
    h = total_m // 60
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def generate_srt(segments: list[dict], output_path: str) -> None:
    """
    Escribe el archivo SRT a partir de los segmentos alineados.

    Args:
        segments: lista de dicts con id, start, end, speaker, text
        output_path: ruta completa del archivo .srt a generar
    """
    lines = []

    for i, seg in enumerate(segments, start=1):
        start_ts = _format_timestamp(seg["start"])
        end_ts = _format_timestamp(seg["end"])
        speaker = seg.get("speaker", "SPEAKER_UNKNOWN")
        text = seg.get("text", "").strip()

        lines.append(str(i))
        lines.append(f"{start_ts} --> {end_ts}")
        lines.append(f"[{speaker}]: {text}")
        lines.append("")  # línea en blanco entre bloques

    with open(output_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    print(f"[export] SRT generado: {output_path} ({len(segments)} bloques)")
