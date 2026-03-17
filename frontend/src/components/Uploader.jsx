import { useState, useRef } from "react";
import styles from "./Uploader.module.css";

const LANGUAGES = [
  { value: "", label: "Autodetectar" },
  { value: "es", label: "Español" },
  { value: "en", label: "English" },
  { value: "ko", label: "한국어" },
  { value: "ja", label: "日本語" },
  { value: "zh", label: "中文" },
  { value: "fr", label: "Français" },
  { value: "de", label: "Deutsch" },
  { value: "pt", label: "Português" },
  { value: "it", label: "Italiano" },
  { value: "ru", label: "Русский" },
  { value: "ar", label: "العربية" },
];

export default function Uploader({ onUpload }) {
  const [file, setFile] = useState(null);
  const [mode, setMode] = useState("transcribe");
  const [language, setLanguage] = useState("");
  const [dragging, setDragging] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [diarize, setDiarize] = useState(true);
  const inputRef = useRef(null);

  const handleFile = (f) => {
    if (f) setFile(f);
  };

  const handleDrop = (e) => {
    e.preventDefault();
    setDragging(false);
    const f = e.dataTransfer.files[0];
    if (f) handleFile(f);
  };

  const handleSubmit = async () => {
    if (!file) return;
    setLoading(true);
    setError(null);
    try {
      await onUpload({ file, mode, language: language || null, diarize });
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className={styles.container}>
      <h2 className={styles.title}>Procesar audio</h2>
      <p className={styles.subtitle}>
        Sube un archivo de audio para transcribir y diarizar hablantes
      </p>

      <div
        className={`${styles.dropzone} ${dragging ? styles.dragging : ""} ${file ? styles.hasFile : ""}`}
        onClick={() => inputRef.current?.click()}
        onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
        onDragLeave={() => setDragging(false)}
        onDrop={handleDrop}
      >
        <input
          ref={inputRef}
          type="file"
          accept="audio/*"
          style={{ display: "none" }}
          onChange={(e) => handleFile(e.target.files[0])}
        />
        {file ? (
          <div className={styles.fileInfo}>
            <span className={styles.fileIcon}>🎵</span>
            <span className={styles.fileName}>{file.name}</span>
            <span className={styles.fileSize}>
              {(file.size / 1e6).toFixed(1)} MB
            </span>
          </div>
        ) : (
          <>
            <span className={styles.dropIcon}>⬆</span>
            <p>Arrastrá el archivo acá o hacé clic para seleccionar</p>
            <p className={styles.hint}>MP3, WAV, M4A, FLAC</p>
          </>
        )}
      </div>

      <div className={styles.options}>
        <div className={styles.field}>
          <label>Idioma del audio</label>
          <select
            value={language}
            onChange={(e) => setLanguage(e.target.value)}
          >
            {LANGUAGES.map((l) => (
              <option key={l.value} value={l.value}>{l.label}</option>
            ))}
          </select>
        </div>

        <div className={styles.field}>
          <label>Modo de procesamiento</label>
          <div className={styles.modeGroup}>
            {[
              { value: "transcribe", label: "Idioma original" },
              { value: "translate", label: "Solo inglés" },
              { value: "both", label: "Ambos" },
            ].map((m) => (
              <button
                key={m.value}
                className={mode === m.value ? styles.modeActive : styles.modeBtn}
                onClick={() => setMode(m.value)}
                type="button"
              >
                {m.label}
              </button>
            ))}
          </div>
        </div>
      </div>

      <div className={styles.diarizeToggle}>
        <button
          type="button"
          className={diarize ? styles.diarizeOn : styles.diarizeOff}
          onClick={() => setDiarize((v) => !v)}
        >
          {diarize ? "✓ Identificar hablantes" : "✗ Sin identificación de hablantes"}
        </button>
        {!diarize && (
          <p className={styles.diarizeHint}>
            El audio se procesará como un solo hablante. Más rápido si no necesitás distinguir voces.
          </p>
        )}
      </div>

      {mode === "both" && (
        <p className={styles.bothNote}>
          Se realizarán dos pasadas completas del pipeline. El proceso tardará
          el doble.
        </p>
      )}

      {error && <p className={styles.errorMsg}>{error}</p>}

      <button
        className={styles.submitBtn}
        onClick={handleSubmit}
        disabled={!file || loading}
      >
        {loading ? "Enviando..." : "Procesar audio"}
      </button>
    </div>
  );
}
