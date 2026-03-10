# voice2srt

Aplicación open source para transcribir audios de conversaciones, identificar hablantes (diarización) y exportar archivos SRT.

**Stack:** WhisperX + pyannote.audio + FastAPI + React
**Sin APIs de pago.** Todo el procesamiento corre localmente.

---

## Requisitos

### Hardware mínimo
- 4 GB de RAM (8+ recomendado)
- CPU de 64 bits (CUDA o Apple Silicon aceleran considerablemente)

### Software
- Python 3.11+
- Node.js 20+
- ffmpeg instalado en el sistema
- Docker + docker-compose (opcional, para despliegue reproducible)

---

## Setup rápido (desarrollo local)

### 1. Clonar el repositorio

```bash
git clone https://github.com/tu-usuario/voice2srt.git
cd voice2srt
```

### 2. Obtener token de Hugging Face (requerido para pyannote)

1. Crear cuenta en [huggingface.co](https://huggingface.co)
2. Aceptar los términos del modelo: [pyannote/speaker-diarization-3.1](https://huggingface.co/pyannote/speaker-diarization-3.1)
3. Generar un token en [huggingface.co/settings/tokens](https://huggingface.co/settings/tokens)

```bash
cp .env.example .env
# Editar .env y poner tu token: HF_TOKEN=hf_xxxx
```

### 3. Instalar dependencias del backend

```bash
cd backend

# Instalar PyTorch según tu hardware ANTES de las otras dependencias:

# CUDA (NVIDIA):
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu118

# MPS / CPU (Mac o sin GPU):
pip install torch torchvision torchaudio

# Luego instalar el resto:
pip install -r requirements.txt
```

### 4. Iniciar backend y frontend

Desde la raíz del proyecto hay dos scripts listos para usar:

```bash
# Terminal 1 — backend (FastAPI en puerto 8000)
./start_backend.sh

# Terminal 2 — frontend (Vite/React en puerto 3000)
./start_frontend.sh
```

Los scripts cargan automáticamente el `.env`, verifican el `HF_TOKEN` e instalan dependencias de Node si hace falta.

Alternativamente, de forma manual:

```bash
# Backend
cd backend && uvicorn main:app --reload --port 8000

# Frontend
cd frontend && npm install && npm run dev
```

Abrir `http://localhost:3000`

---

## Docker (despliegue reproducible)

```bash
cp .env.example .env
# Editar .env con tu HF_TOKEN

docker-compose up --build
```

> **Nota para CUDA:** Requiere [nvidia-container-toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/install-guide.html) instalado. Descomentar la sección `deploy` en `docker-compose.yml`.

> **Nota para Mac Apple Silicon (MPS):** Docker en Mac no expone MPS al contenedor. Se recomienda el setup nativo (sección anterior).

---

## Selección automática de modelo

El sistema detecta el hardware disponible y elige el modelo de Whisper apropiado:

| Hardware disponible | Modelo | compute_type |
|---|---|---|
| CUDA ≥ 8 GB VRAM | large-v3 | float16 |
| CUDA 4–8 GB (ej: GTX 980Ti) | large-v3 | int8 |
| CUDA 2–4 GB | medium | int8 |
| Mac (MPS) ≥ 16 GB RAM | large-v3 | int8 |
| Mac (MPS) ≥ 8 GB RAM | medium | int8 |
| CPU / Mac < 8 GB RAM | small | int8 |

> **Nota:** WhisperX usa ctranslate2 (faster-whisper) que corre en CPU incluso en Mac M-series. El device MPS se utiliza solo para pyannote. Los modelos de Whisper se mantienen en memoria entre requests para evitar recargas de disco.

---

## Uso

1. Abrir `http://localhost:3000`
2. Subir un archivo de audio (MP3, WAV, M4A, FLAC)
3. Seleccionar idioma (o dejar en autodetectar) y modo:
   - **Idioma original** — transcripción sin traducir
   - **Solo inglés** — traducción directa a inglés vía WhisperX
   - **Ambos** — dos pasadas independientes, SRT separado para cada una
4. Esperar el procesamiento (el progreso se muestra en tiempo real con etapa actual)
5. Revisar y editar los segmentos en la interfaz:
   - **Click en cualquier segmento** → el reproductor salta al tiempo de inicio de ese segmento
   - **Edición inline** de texto y timestamps por segmento
   - La lista muestra ~6 segmentos a la vez; el segmento activo queda centrado con scroll suave
   - **Toggle de idioma** (visible si se procesaron ambos modos) para cambiar entre SRTs
6. Guardar ediciones con el botón **Guardar** y exportar con **Exportar SRT**

---

## Pipeline de procesamiento

El pipeline guarda un checkpoint JSON tras cada etapa. Si el proceso se interrumpe, se reanuda desde el último checkpoint sin reprocesar etapas anteriores. Se puede forzar el reintento desde la UI con el botón **Retry**.

```
audio (input)
  ↓
[ETAPA 1] WhisperX — transcripción/traducción + alineación de palabras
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

Cuando el modo es `both`, se ejecutan dos pasadas completas con checkpoints independientes (`*_transcribe.json` y `*_translate.json`).

---

## Estructura del proyecto

```
voice2srt/
├── .env.example
├── docker-compose.yml
├── start_backend.sh         ← script de inicio del backend
├── start_frontend.sh        ← script de inicio del frontend
├── backend/
│   ├── main.py              ← API FastAPI (endpoints + orquestación del pipeline)
│   ├── requirements.txt
│   ├── Dockerfile
│   ├── jobs/                ← directorio de jobs (audio + checkpoints por UUID)
│   └── pipeline/
│       ├── transcribe.py    ← WhisperX con caché de modelos y selección automática
│       ├── diarize.py       ← pyannote + conversión a WAV mono 16kHz via ffmpeg
│       ├── align.py         ← alineación segmentos + hablantes
│       └── export.py        ← generación SRT con etiquetas de hablante
└── frontend/
    ├── package.json
    ├── vite.config.js
    └── src/
        ├── App.jsx                      ← estado global, polling, handlers
        └── components/
            ├── Uploader.jsx             ← formulario de carga con opciones de modo/idioma
            ├── Player.jsx               ← reproductor WaveSurfer (expone seekTo via ref)
            ├── StatusBar.jsx            ← progreso en tiempo real + botón retry
            ├── SegmentList.jsx          ← ventana de ~6 segmentos con scroll centrado
            └── SegmentItem.jsx          ← item cliqueable: click → seek, edición inline
```

---

## API endpoints

| Método | Endpoint | Descripción |
|---|---|---|
| `POST` | `/process` | Inicia pipeline (file, mode, language) |
| `POST` | `/reprocess/{job_id}` | Reintenta desde el último checkpoint disponible |
| `GET` | `/status/{job_id}` | Estado actual y etapa del job |
| `GET` | `/segments/{job_id}?mode=` | Devuelve segmentos editables (JSON) |
| `PUT` | `/segments/{job_id}?mode=` | Guarda ediciones del usuario |
| `GET` | `/export/{job_id}?mode=` | Regenera y descarga el SRT con ediciones aplicadas |
| `GET` | `/audio/{job_id}` | Sirve el audio al frontend |

---

## Formato de salida SRT

```
1
00:00:00,820 --> 00:00:04,100
[SPEAKER_00]: Hola, hoy comenzamos la reunión.

2
00:00:04,500 --> 00:00:08,300
[SPEAKER_01]: Sí, estoy listo.
```

El hablante se incluye en el texto para máxima compatibilidad con cualquier player de subtítulos.

---

## Licencia

MIT
