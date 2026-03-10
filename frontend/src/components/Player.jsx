import { forwardRef, useEffect, useImperativeHandle, useRef, useState } from "react";
import WaveSurfer from "wavesurfer.js";
import styles from "./Player.module.css";

const Player = forwardRef(function Player({ jobId, apiBase, onTimeUpdate }, ref) {
  const containerRef = useRef(null);
  const wsRef = useRef(null);
  const [playing, setPlaying] = useState(false);
  const [duration, setDuration] = useState(0);
  const [currentTime, setCurrentTime] = useState(0);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    if (!containerRef.current || !jobId) return;

    const ws = WaveSurfer.create({
      container: containerRef.current,
      waveColor: "#2e3147",
      progressColor: "#6c63ff",
      cursorColor: "#6c63ff",
      height: 72,
      barWidth: 2,
      barGap: 1,
      barRadius: 2,
      normalize: true,
      backend: "WebAudio",
    });

    ws.load(`${apiBase}/audio/${jobId}`);

    ws.on("ready", () => {
      setDuration(ws.getDuration());
      setReady(true);
    });

    ws.on("timeupdate", (t) => {
      setCurrentTime(t);
      onTimeUpdate?.(t);
    });

    ws.on("play", () => setPlaying(true));
    ws.on("pause", () => setPlaying(false));
    ws.on("finish", () => setPlaying(false));

    wsRef.current = ws;

    return () => ws.destroy();
  }, [jobId]);

  // Expone seekTo(segundos) al padre vía ref
  useImperativeHandle(ref, () => ({
    seekTo(seconds) {
      const ws = wsRef.current;
      if (!ws) return;
      const dur = ws.getDuration();
      if (!dur) return;
      ws.seekTo(Math.max(0, Math.min(seconds / dur, 1)));
    },
  }));

  const togglePlay = () => {
    wsRef.current?.playPause();
  };

  const seek = (e) => {
    if (!wsRef.current || !duration) return;
    const rect = e.currentTarget.getBoundingClientRect();
    const ratio = (e.clientX - rect.left) / rect.width;
    wsRef.current.seekTo(ratio);
  };

  const fmt = (s) => {
    const m = Math.floor(s / 60);
    const sec = Math.floor(s % 60);
    return `${m}:${sec.toString().padStart(2, "0")}`;
  };

  return (
    <div className={styles.player}>
      <button
        className={styles.playBtn}
        onClick={togglePlay}
        disabled={!ready}
        aria-label={playing ? "Pausar" : "Reproducir"}
      >
        {playing ? "⏸" : "▶"}
      </button>

      <div className={styles.waveWrap}>
        <div ref={containerRef} className={styles.wave} />
        <div className={styles.times}>
          <span>{fmt(currentTime)}</span>
          <span>{fmt(duration)}</span>
        </div>
      </div>
    </div>
  );
});

export default Player;
