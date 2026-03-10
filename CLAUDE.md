# CLAUDE.md — Proyecto de Transcripción y Diarización de Audio

## Descripción general

Aplicación open source para procesar audios de conversaciones, transcribirlos con identificación de hablantes (diarización) y exportar archivos SRT. Diseñada para ser reproducible en cualquier máquina con capacidad suficiente.

Repositorio público. Todo el stack es open source y sin dependencias de pago.

---

## Hardware de referencia

| Máquina | Rol | Device |
|---|---|---|
| Mac M4 Max 36GB RAM unificada | Desarrollo | MPS |
| PC GTX 980Ti 6GB VRAM | Producción / validación | CUDA |
| Cualquier otra máquina | Usuario general | CPU fallback |

El sistema detecta automáticamente el device disponible:

```python
import torch

def get_device():
    if torch.cuda.is_available():
        return "cuda"
    elif torch.backends.mps.is_available():
        return "mps"
    else:
        return "cpu"
```

### Modelo de Whisper según hardware disponible

| VRAM / RAM disponible | Modelo recomendado | compute_type |
|---|---|---|
| CUDA ≥ 8 GB | large-v3 | float16 |
| CUDA 4–8 GB (ej: GTX 980Ti) | large-v3 | int8 |
| CUDA 2–4 GB | medium | int8 |
| Mac (MPS) ≥ 16 GB RAM | large-v3 | int8 |
| Mac (MPS) ≥ 8 GB RAM | medium | int8 |
| CPU / Mac < 8 GB | small | int8 |

> **Importante:** WhisperX usa ctranslate2 (faster-whisper) internamente, que **no soporta MPS**. En Mac, el device para Whisper se fuerza a CPU. MPS solo se usa para pyannote.audio.

---

## Stack tecnológico

| Capa | Tecnología | Licencia |
|---|---|---|
| Transcripción + diarización | WhisperX (from GitHub) + pyannote.audio 3.1 | MIT / Apache 2.0 |
| Backend | FastAPI + uvicorn | MIT |
| Frontend | React 18 + Vite | MIT |
| Audio UI | WaveSurfer.js 7 | BSD |
| HTTP cliente | axios | MIT |
| Formato de datos intermedios | JSON (checkpoints) | — |
| Formato de salida | SRT | — |
| Reproducibilidad | Docker + docker-compose | — |

---

## Pipeline de procesamiento

El pipeline corre de forma secuencial y guarda un checkpoint JSON después de cada etapa. Si el proceso se interrumpe, retoma desde el último checkpoint disponible sin reprocesar etapas anteriores.

```
audio (input: MP3, WAV, M4A, FLAC)
  ↓
[ETAPA 1] WhisperX — transcripción o traducción + alineación de palabras
  → checkpoint_01_whisper.json
  ↓
[ETAPA 2] pyannote.audio — diarización (hasta 8 hablantes)
  → checkpoint_02_diarization.json
  ↓
[ETAPA 3] Alineación de segmentos con hablantes
  → checkpoint_03_aligned.json
  ↓
[ETAPA 4] Generación de SRT
  → output_[lang].srt
```

### Modos de procesamiento

| Modo | Pasadas de Whisper | Output |
|---|---|---|
| Idioma original | 1 (modo `transcribe`) | `output_[lang].srt` |
| Inglés | 1 (modo `translate`) | `output_en.srt` |
| Ambos | 2 (una por modo) | `output_[lang].srt` + `output_en.srt` |

Cuando el usuario elige `both`, se realizan **dos pasadas independientes** del pipeline completo, cada una con sus propios checkpoints (con sufijo `_transcribe` y `_translate`).

### Detalles de implementación del pipeline

- **Etapa 1 (WhisperX):** Los modelos de Whisper y de alineación de palabras se cachean en memoria entre requests para evitar recargas de disco (~30s) o re-descargas. El caché se invalida si cambia el modelo, device, compute_type o idioma de alineación.
- **Etapa 2 (pyannote):** El audio se convierte a WAV mono 16kHz con ffmpeg (subprocess) antes de diarizarlo, porque soundfile y pyannote no leen m4a/mp3 directamente. El archivo WAV temporal se elimina al terminar.
- **Estado en memoria + disco:** Cada job guarda su estado en `status.json` además de en memoria, para sobrevivir reinicios del servidor.
- **Reintento:** El endpoint `/reprocess/{job_id}` reutiliza el audio y parámetros ya guardados y respeta los checkpoints existentes.

### Estructura del JSON intermedio (checkpoint_03_aligned.json)

```json
{
  "audio_file": "conversacion_01.mp3",
  "language": "ko",
  "mode": "transcribe",
  "duration": 342.5,
  "segments": [
    {
      "id": 1,
      "start": 0.82,
      "end": 4.10,
      "duration": 3.28,
      "speaker": "SPEAKER_00",
      "text": "안녕하세요, 오늘 회의를 시작하겠습니다"
    }
  ]
}
```

---

## Backend — FastAPI

### Endpoints implementados

```
POST   /process               → lanza pipeline (recibe: file, mode, language)
POST   /reprocess/{job_id}    → reintenta pipeline desde el último checkpoint
GET    /status/{job_id}       → estado actual y etapa del job
GET    /segments/{job_id}     → devuelve checkpoint_03_aligned (JSON editable)
PUT    /segments/{job_id}     → guarda ediciones del usuario sobre el checkpoint
GET    /export/{job_id}       → regenera SRT desde el checkpoint y lo descarga
GET    /audio/{job_id}        → sirve el audio original al frontend
```

### Parámetros importantes

- `mode`: `"transcribe"` | `"translate"` | `"both"`
- `language`: código ISO (ej: `"ko"`, `"es"`). `null` = autodetección por WhisperX
- `?mode=` en `/segments` y `/export`: selecciona qué pasada devolver en modo `both`

### Notas de macOS

El backend aplica un fix de SSL al inicio para que las descargas de modelos de HuggingFace funcionen correctamente en macOS:

```python
import certifi
os.environ.setdefault("SSL_CERT_FILE", certifi.where())
os.environ.setdefault("REQUESTS_CA_BUNDLE", certifi.where())
```

---

## Frontend — React

### Componentes

| Componente | Responsabilidad |
|---|---|
| `App.jsx` | Estado global (job, segmentos, tiempo, modo). Polling de `/status`. Handlers de seek, edición, guardado y exportación. |
| `Uploader.jsx` | Formulario de carga con selección de modo e idioma. |
| `Player.jsx` | Reproductor WaveSurfer.js. Expone `seekTo(seconds)` al padre vía `forwardRef` + `useImperativeHandle`. |
| `StatusBar.jsx` | Muestra etapa y progreso en tiempo real. Botón **Retry** que llama a `/reprocess`. |
| `SegmentList.jsx` | Ventana de ~6 segmentos (altura fija 420px, overflow scroll oculto). Scroll centrado suave al segmento activo usando `container.scrollTo()`. |
| `SegmentItem.jsx` | Tarjeta de segmento. Click en el ítem → seek al tiempo de inicio. Botón **Editar** con `stopPropagation`. Edición inline de texto y timestamps. |

### Comportamientos clave del frontend

- **Sincronización audio → lista:** `currentTime` del player se actualiza vía `onTimeUpdate` de WaveSurfer. `App` busca el segmento activo y lo pasa como `activeId` a `SegmentList`.
- **Scroll tipo teleprompter:** `SegmentList` mantiene el segmento activo centrado en la ventana con `container.scrollTo({ behavior: "smooth" })`. El `padding: 180px 0` en la lista permite que el primer y último segmento también se centren.
- **Click → seek:** Click en `SegmentItem` llama `onSeek(segment.start)` → `App.handleSegmentClick` → `playerRef.current.seekTo(startTime)` → `WaveSurfer.seekTo(ratio)`.
- **Fade de bordes:** El wrapper de `SegmentList` usa pseudo-elementos `::before`/`::after` con `position: absolute` para el efecto de fade (NO usa `mask-image`, que causaba conflictos de GPU compositing con el canvas de WaveSurfer).
- **Toggle de idioma:** Solo visible cuando `hasBoth === true`. Cambia `langMode` y recarga segmentos con `GET /segments?mode=`.
- **Caché del player:** `Player` se monta una sola vez por `jobId`. El modelo WaveSurfer se destruye al desmontar el componente.
- **Colores por hablante:** Hasta 8 hablantes con colores distintos definidos en variables CSS (`--sp0` a `--sp7`).

### Variables de entorno del frontend

```
VITE_API_URL=http://localhost:8000   # URL del backend (vacío = mismo origen)
```

---

## Estructura del repositorio

```
/
├── README.md                     ← descripción, requisitos, quickstart
├── CLAUDE.md                     ← este archivo
├── docker-compose.yml            ← orquestación para reproducibilidad
├── .env.example                  ← variables de entorno necesarias (HF_TOKEN)
├── start_backend.sh              ← script de inicio del backend (carga .env, lanza uvicorn)
├── start_frontend.sh             ← script de inicio del frontend (npm install si falta, npm run dev)
├── backend/
│   ├── requirements.txt
│   ├── main.py
│   ├── jobs/                     ← directorio de jobs (UUID/audio + checkpoints + status.json)
│   └── pipeline/
│       ├── transcribe.py         ← WhisperX + caché de modelos + detección de hardware
│       ├── diarize.py            ← pyannote + conversión WAV via ffmpeg + soundfile
│       ├── align.py              ← alineación segmentos + hablantes
│       └── export.py             ← generación SRT
├── frontend/
│   ├── package.json
│   ├── vite.config.js
│   └── src/
│       ├── App.jsx
│       ├── App.module.css
│       ├── index.css             ← variables CSS globales + colores de hablantes
│       └── components/
│           ├── Player.jsx / .module.css
│           ├── SegmentList.jsx / .module.css
│           ├── SegmentItem.jsx / .module.css
│           ├── StatusBar.jsx / .module.css
│           └── Uploader.jsx / .module.css
└── docs/
    └── setup.md                  ← instrucciones por tipo de hardware
```

---

## Consideraciones para open source

### Token de Hugging Face (único paso manual)
pyannote.audio requiere aceptar los términos de uso del modelo en Hugging Face y generar un token de acceso. Este token se configura como variable de entorno:

```bash
HF_TOKEN=hf_xxxxxxxxxxxxxxxxxx
```

Documentar claramente en el README los pasos para obtenerlo. Es gratuito.

### Docker y reproducibilidad
- `docker-compose.yml` debe manejar los tres escenarios: CUDA, MPS, CPU
- Para CUDA se necesita `nvidia-docker` instalado en el host
- Para MPS (Mac Apple Silicon) Docker tiene limitaciones — documentar instalación nativa como alternativa
- El README incluye requisitos mínimos de hardware y pasos claros para cada plataforma

### Variables de entorno
Usar `.env.example` como plantilla. Nunca commitear `.env` con tokens reales.

---

## Decisiones de diseño tomadas

- **Sin APIs de pago ni modelos externos.** Todo el procesamiento es local.
- **Checkpoints por etapa** para tolerancia a fallos y reanudación. El endpoint `/reprocess` respeta los checkpoints existentes.
- **SRT con etiqueta de hablante en el texto** — formato `[SPEAKER_00]: texto` para máxima compatibilidad con cualquier player.
- **Dos pasadas independientes** cuando el usuario elige ambos idiomas — timestamps propios para cada SRT, checkpoints separados.
- **Detección automática de device y modelo** según hardware disponible en la máquina que ejecuta.
- **Caché de modelos en memoria** — Whisper y el modelo de alineación de palabras se cachean entre requests para evitar recargas.
- **ffmpeg para conversión de audio** — pyannote no lee m4a/mp3 directamente. Se convierte a WAV mono 16kHz con subprocess (ffmpeg debe estar instalado en el sistema).
- **Fix SSL en macOS** — certifi se aplica al inicio del backend para habilitar descargas de modelos de HuggingFace sin errores de certificado.
- **Ventana de segmentos tipo teleprompter** — SegmentList muestra ~6 segmentos con scroll centrado suave; el segmento activo siempre queda al centro de la ventana.
- **Click en segmento → seek** — Player expone `seekTo(seconds)` vía `forwardRef` + `useImperativeHandle`; SegmentItem dispara el seek al hacer click, con `stopPropagation` en el botón Editar.
- **Pseudo-elementos para fade en lugar de mask-image** — `mask-image` fuerza GPU compositing que conflictuaba con el canvas de WaveSurfer. Se usan `::before`/`::after` con `pointer-events: none` en su lugar.
