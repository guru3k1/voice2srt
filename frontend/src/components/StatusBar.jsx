import styles from "./StatusBar.module.css";

const STAGE_LABELS = {
  queued: "En cola",
  whisper: "Transcribiendo (WhisperX)",
  whisper_transcribe: "Transcribiendo — idioma original",
  whisper_translate: "Traduciendo al inglés",
  diarization: "Diarizando hablantes (pyannote)",
  diarization_transcribe: "Diarizando — idioma original",
  diarization_translate: "Diarizando — inglés",
  alignment: "Alineando segmentos",
  alignment_transcribe: "Alineando — idioma original",
  alignment_translate: "Alineando — inglés",
  export: "Generando SRT",
  done: "Completado",
  error: "Error",
};

const STAGE_ORDER = ["queued", "whisper", "diarization", "alignment", "export", "done"];

function getStageIndex(stage) {
  if (!stage) return 0;
  const base = stage.replace(/_transcribe|_translate/, "");
  return STAGE_ORDER.indexOf(base);
}

export default function StatusBar({ status, onRetry }) {
  if (!status) return null;

  const { stage, progress, error } = status;
  const isError = stage === "error";
  const isDone = stage === "done";
  const stageIdx = getStageIndex(stage);
  const pct = isDone ? 100 : Math.round((stageIdx / (STAGE_ORDER.length - 1)) * 100);

  return (
    <div className={`${styles.bar} ${isError ? styles.error : ""} ${isDone ? styles.done : ""}`}>
      <div className={styles.top}>
        <span className={styles.label}>
          {isError ? "❌ Error" : isDone ? "✓ Listo" : "⏳ " + (STAGE_LABELS[stage] || stage)}
        </span>
        <div className={styles.topRight}>
          {isError && onRetry && (
            <button className={styles.retryBtn} onClick={onRetry}>
              ↺ Reprocesar
            </button>
          )}
          <span className={styles.pct}>{pct}%</span>
        </div>
      </div>
      <div className={styles.track}>
        <div
          className={styles.fill}
          style={{ width: `${pct}%` }}
        />
      </div>
      {progress && (
        <p className={styles.progress}>{isError ? error : progress}</p>
      )}
    </div>
  );
}
