import { useState, useEffect, useRef } from "react";
import axios from "axios";
import Uploader from "./components/Uploader";
import Player from "./components/Player";
import SegmentList from "./components/SegmentList";
import StatusBar from "./components/StatusBar";
import styles from "./App.module.css";

const API = import.meta.env.VITE_API_URL || "";

const POLL_INTERVAL = 2000;

export default function App() {
  const [jobId, setJobId] = useState(null);
  const [status, setStatus] = useState(null);
  const [segments, setSegments] = useState(null);
  const [langMode, setLangMode] = useState("transcribe"); // "transcribe" | "translate"
  const [hasBoth, setHasBoth] = useState(false);
  const [currentTime, setCurrentTime] = useState(0);
  const [activeSegmentId, setActiveSegmentId] = useState(null);

  const pollRef = useRef(null);
  const playerRef = useRef(null);

  // Polling de estado del job
  useEffect(() => {
    if (!jobId) return;

    const poll = async () => {
      try {
        const { data } = await axios.get(`${API}/status/${jobId}`);
        setStatus(data);

        if (data.stage === "done") {
          clearInterval(pollRef.current);
          loadSegments(langMode);
        } else if (data.stage === "error") {
          clearInterval(pollRef.current);
        }
      } catch (e) {
        console.error("Error polling status:", e);
      }
    };

    pollRef.current = setInterval(poll, POLL_INTERVAL);
    poll();

    return () => clearInterval(pollRef.current);
  }, [jobId]);

  // Cargar segmentos cuando cambia el modo de idioma
  useEffect(() => {
    if (status?.stage === "done" && jobId) {
      loadSegments(langMode);
    }
  }, [langMode]);

  // Actualizar segmento activo según tiempo de reproducción
  useEffect(() => {
    if (!segments) return;
    const active = segments.find(
      (s) => currentTime >= s.start && currentTime <= s.end
    );
    setActiveSegmentId(active?.id ?? null);
  }, [currentTime, segments]);

  const loadSegments = async (mode) => {
    try {
      const { data } = await axios.get(`${API}/segments/${jobId}?mode=${mode}`);
      setSegments(data.segments);
    } catch (e) {
      console.error("Error cargando segmentos:", e);
    }
  };

  const handleUpload = async ({ file, mode, language, diarize }) => {
    const form = new FormData();
    form.append("file", file);
    form.append("mode", mode);
    if (language) form.append("language", language);
    form.append("diarize", diarize);

    setHasBoth(mode === "both");
    setStatus({ stage: "queued", progress: "Enviando archivo..." });
    setSegments(null);

    try {
      const { data } = await axios.post(`${API}/process`, form);
      setJobId(data.job_id);
    } catch (e) {
      setHasBoth(false);
      setStatus(null);
      const isNetworkError = !e.response;
      throw new Error(
        isNetworkError
          ? "No se pudo conectar con el backend. Verificá que el servidor esté corriendo."
          : `Error del servidor: ${e.response?.status} ${e.response?.statusText}`
      );
    }
  };

  const handleSegmentChange = (updatedSegment) => {
    setSegments((prev) =>
      prev.map((s) => (s.id === updatedSegment.id ? updatedSegment : s))
    );
  };

  const handleSave = async () => {
    const { data: current } = await axios.get(`${API}/segments/${jobId}?mode=${langMode}`);
    await axios.put(`${API}/segments/${jobId}?mode=${langMode}`, {
      ...current,
      segments,
    });
  };

  const handleSegmentClick = (startTime) => {
    playerRef.current?.seekTo(startTime);
  };

  const handleExport = () => {
    window.open(`${API}/export/${jobId}?mode=${langMode}`, "_blank");
  };

  const handleReset = () => {
    clearInterval(pollRef.current);
    setJobId(null);
    setStatus(null);
    setSegments(null);
    setLangMode("transcribe");
    setHasBoth(false);
    setCurrentTime(0);
    setActiveSegmentId(null);
  };

  const handleRetry = async () => {
    try {
      setStatus({ stage: "queued", progress: "Reintentando..." });
      setSegments(null);
      await axios.post(`${API}/reprocess/${jobId}`);
      // Reactivar polling
      clearInterval(pollRef.current);
      pollRef.current = setInterval(async () => {
        const { data } = await axios.get(`${API}/status/${jobId}`);
        setStatus(data);
        if (data.stage === "done") {
          clearInterval(pollRef.current);
          loadSegments(langMode);
        } else if (data.stage === "error") {
          clearInterval(pollRef.current);
        }
      }, 2000);
    } catch (e) {
      console.error("Error al reprocesar:", e);
    }
  };

  const isDone = status?.stage === "done";

  return (
    <div className={styles.layout}>
      <header className={styles.header}>
        <h1 className={styles.logo}>voice2srt</h1>
        {jobId && (
          <div className={styles.headerActions}>
            <button className={styles.resetBtn} onClick={handleReset}>
              ← Nuevo archivo
            </button>
            {isDone && hasBoth && (
              <div className={styles.langToggle}>
                <button
                  className={langMode === "transcribe" ? styles.active : ""}
                  onClick={() => setLangMode("transcribe")}
                >
                  Original
                </button>
                <button
                  className={langMode === "translate" ? styles.active : ""}
                  onClick={() => setLangMode("translate")}
                >
                  English
                </button>
              </div>
            )}
            {isDone && (
              <>
                <button className={styles.saveBtn} onClick={handleSave}>
                  Guardar
                </button>
                <button className={styles.exportBtn} onClick={handleExport}>
                  Exportar SRT
                </button>
              </>
            )}
          </div>
        )}
      </header>

      <main className={styles.main}>
        {!jobId ? (
          <Uploader onUpload={handleUpload} />
        ) : (
          <>
            <StatusBar status={status} onRetry={handleRetry} />

            {jobId && (
              <Player
                ref={playerRef}
                jobId={jobId}
                apiBase={API}
                onTimeUpdate={setCurrentTime}
              />
            )}

            {segments && (
              <SegmentList
                segments={segments}
                activeId={activeSegmentId}
                onChange={handleSegmentChange}
                onSegmentClick={handleSegmentClick}
              />
            )}
          </>
        )}
      </main>
    </div>
  );
}
