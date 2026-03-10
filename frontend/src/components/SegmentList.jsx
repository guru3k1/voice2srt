import { useEffect, useRef } from "react";
import SegmentItem from "./SegmentItem";
import styles from "./SegmentList.module.css";

export default function SegmentList({ segments, activeId, onChange, onSegmentClick }) {
  const activeRef = useRef(null);
  const windowRef = useRef(null);

  // Scroll suave al segmento activo, manteniéndolo centrado en la ventana
  useEffect(() => {
    const container = windowRef.current;
    const el = activeRef.current;
    if (!container || !el) return;

    const containerCenter = container.clientHeight / 2;
    const elOffsetTop = el.offsetTop;
    const elHeight = el.clientHeight;

    container.scrollTo({
      top: elOffsetTop - containerCenter + elHeight / 2,
      behavior: "smooth",
    });
  }, [activeId]);

  if (!segments?.length) return null;

  return (
    <div className={styles.wrapper}>
      <div ref={windowRef} className={styles.window}>
        <div className={styles.list}>
          {segments.map((seg) => (
            <SegmentItem
              key={seg.id}
              segment={seg}
              isActive={seg.id === activeId}
              ref={seg.id === activeId ? activeRef : null}
              onChange={onChange}
              onSeek={onSegmentClick}
            />
          ))}
        </div>
      </div>
    </div>
  );
}
