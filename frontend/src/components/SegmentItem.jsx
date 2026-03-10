import { forwardRef, useState } from "react";
import styles from "./SegmentItem.module.css";

// Colores por hablante (hasta 8)
const SPEAKER_COLORS = [
  "var(--sp0)", "var(--sp1)", "var(--sp2)", "var(--sp3)",
  "var(--sp4)", "var(--sp5)", "var(--sp6)", "var(--sp7)",
];

function speakerColor(speaker) {
  if (!speaker) return SPEAKER_COLORS[0];
  const match = speaker.match(/\d+$/);
  const idx = match ? parseInt(match[0], 10) % 8 : 0;
  return SPEAKER_COLORS[idx];
}

function fmtTime(s) {
  const m = Math.floor(s / 60);
  const sec = (s % 60).toFixed(2);
  return `${m}:${sec.toString().padStart(5, "0")}`;
}

const SegmentItem = forwardRef(function SegmentItem({ segment, isActive, onChange, onSeek }, ref) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState({ ...segment });

  const color = speakerColor(segment.speaker);

  const handleSave = () => {
    onChange({
      ...segment,
      ...draft,
      start: parseFloat(draft.start),
      end: parseFloat(draft.end),
    });
    setEditing(false);
  };

  const handleCancel = () => {
    setDraft({ ...segment });
    setEditing(false);
  };

  return (
    <div
      ref={ref}
      className={`${styles.item} ${isActive ? styles.active : ""}`}
      style={{ "--speaker-color": color }}
      onClick={() => !editing && onSeek?.(segment.start)}
    >
      <div className={styles.sidebar}>
        <span className={styles.speakerDot} />
        <span className={styles.speakerLabel}>{segment.speaker?.replace("SPEAKER_", "SP")}</span>
      </div>

      <div className={styles.body}>
        {editing ? (
          <div className={styles.editForm}>
            <div className={styles.timeRow}>
              <label>Inicio</label>
              <input
                type="number"
                step="0.01"
                value={draft.start}
                onChange={(e) => setDraft((d) => ({ ...d, start: e.target.value }))}
              />
              <label>Fin</label>
              <input
                type="number"
                step="0.01"
                value={draft.end}
                onChange={(e) => setDraft((d) => ({ ...d, end: e.target.value }))}
              />
            </div>
            <textarea
              rows={3}
              value={draft.text}
              onChange={(e) => setDraft((d) => ({ ...d, text: e.target.value }))}
            />
            <div className={styles.editActions}>
              <button className={styles.cancelBtn} onClick={handleCancel}>Cancelar</button>
              <button className={styles.saveBtn} onClick={handleSave}>Guardar</button>
            </div>
          </div>
        ) : (
          <>
            <div className={styles.meta}>
              <span className={styles.time}>
                {fmtTime(segment.start)} → {fmtTime(segment.end)}
              </span>
              <button
                className={styles.editBtn}
                onClick={(e) => { e.stopPropagation(); setDraft({ ...segment }); setEditing(true); }}
              >
                Editar
              </button>
            </div>
            <p className={`${styles.text} ${isActive ? styles.activeText : ""}`}>
              {segment.text}
            </p>
          </>
        )}
      </div>
    </div>
  );
});

export default SegmentItem;
