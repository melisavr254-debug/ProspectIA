import { useEffect, useReducer, useRef } from "react";
import { API_URL } from "../config/api";
import { apiFetch, getToken } from "../utils/auth";
import AudioPreview from "./AudioPreview";

const formatTime = (value) => {
  const minutes = Math.floor(value / 60);
  const secs = value % 60;

  return `${String(minutes).padStart(2, "0")}:${String(secs).padStart(
    2,
    "0"
  )}`;
};

const MicIcon = () => (
  <svg width="40" height="40" viewBox="0 0 24 24" fill="none" aria-hidden="true">
    <path
      d="M12 15a3 3 0 0 0 3-3V6a3 3 0 0 0-6 0v6a3 3 0 0 0 3 3Z"
      fill="currentColor"
    />
    <path
      d="M19 11a1 1 0 1 0-2 0 5 5 0 0 1-10 0 1 1 0 1 0-2 0 7 7 0 0 0 6 6.93V20H9a1 1 0 1 0 0 2h6a1 1 0 1 0 0-2h-2v-2.07A7 7 0 0 0 19 11Z"
      fill="currentColor"
    />
  </svg>
);

const PauseIcon = () => (
  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" aria-hidden="true">
    <rect x="6" y="5" width="4" height="14" rx="1" fill="currentColor" />
    <rect x="14" y="5" width="4" height="14" rx="1" fill="currentColor" />
  </svg>
);

const StopIcon = () => (
  <svg width="14" height="14" viewBox="0 0 24 24" fill="none" aria-hidden="true">
    <rect x="5" y="5" width="14" height="14" rx="2" fill="currentColor" />
  </svg>
);

const PlayIcon = () => (
  <svg width="14" height="14" viewBox="0 0 24 24" fill="none" aria-hidden="true">
    <path
      d="M7 5.5v13a1 1 0 0 0 1.53.85l10.5-6.5a1 1 0 0 0 0-1.7L8.53 4.65A1 1 0 0 0 7 5.5Z"
      fill="currentColor"
    />
  </svg>
);

const roundedRect = (ctx, x, y, width, height, radius) => {
  const r = Math.min(radius, height / 2, width / 2);
  ctx.beginPath();
  ctx.moveTo(x + r, y);
  ctx.arcTo(x + width, y, x + width, y + height, r);
  ctx.arcTo(x + width, y + height, x, y + height, r);
  ctx.arcTo(x, y + height, x, y, r);
  ctx.arcTo(x, y, x + width, y, r);
  ctx.closePath();
};

const initialRecorderState = {
  recording: false,
  paused: false,
  audioUrl: "",
  savedAudioUrl: "",
  savedFilename: "",
  processing: false,
  message: "",
  messageType: "info",
  seconds: 0,
};

function recorderReducer(state, action) {
  if (action.type === "tick") return { ...state, seconds: state.seconds + 1 };
  return { ...state, [action.type]: action.value };
}

export default function AudioRecorder({
  callId,
  onEnsureCall,
  onProcessingStarted,
  onAnalysisReady,
  onProcessingFailed,
  onRecordingStarted,
}) {
  const mediaRecorderRef = useRef(null);
  const chunksRef = useRef([]);
  const streamRef = useRef(null);
  const intervalRef = useRef(null);
  const isMountedRef = useRef(true);
  const uploadAbortControllerRef = useRef(null);
  const analyserRef = useRef(null);
  const audioContextRef = useRef(null);
  const animationRef = useRef(null);
  const canvasRef = useRef(null);
  const activeCallIdRef = useRef(callId || null);

  const [state, dispatch] = useReducer(recorderReducer, initialRecorderState);
  const { recording, paused, audioUrl, savedAudioUrl, savedFilename, processing, message, messageType, seconds } = state;

  const phase = recording
    ? (paused ? "paused" : "recording")
    : processing
    ? "processing"
    : savedAudioUrl
    ? "completed"
    : "idle";

  useEffect(() => {
    if (callId) {
      activeCallIdRef.current = callId;
    }
  }, [callId]);

  useEffect(() => {
    return () => {
      if (audioUrl) {
        URL.revokeObjectURL(audioUrl);
      }
    };
  }, [audioUrl]);

  const stopTimer = () => {
    if (intervalRef.current) {
      clearInterval(intervalRef.current);
      intervalRef.current = null;
    }
  };

  const resumeTimer = () => {
    stopTimer();

    intervalRef.current = setInterval(() => {
      dispatch({ type: "tick" });
    }, 1000);
  };

  const startTimer = () => {
    dispatch({ type: "seconds", value: 0 });
    resumeTimer();
  };

  const stopMicrophone = () => {
    streamRef.current?.getTracks().forEach((track) => track.stop());
    streamRef.current = null;
  };

  const stopWaveform = () => {
    if (animationRef.current) {
      cancelAnimationFrame(animationRef.current);
      animationRef.current = null;
    }

    if (audioContextRef.current) {
      audioContextRef.current.close().catch(() => {});
      audioContextRef.current = null;
      analyserRef.current = null;
    }
  };

  useEffect(() => {
    isMountedRef.current = true;

    return () => {
      isMountedRef.current = false;
      stopTimer();
      uploadAbortControllerRef.current?.abort();

      const mediaRecorder = mediaRecorderRef.current;
      if (mediaRecorder && (mediaRecorder.state === "recording" || mediaRecorder.state === "paused")) {
        mediaRecorder.onstop = null;
        mediaRecorder.stop();
      }

      chunksRef.current = [];
      stopMicrophone();
      stopWaveform();
    };
  }, []);

  const drawWaveform = () => {
    const canvas = canvasRef.current;
    const analyser = analyserRef.current;

    if (!canvas || !analyser) {
      animationRef.current = requestAnimationFrame(drawWaveform);
      return;
    }

    const ctx = canvas.getContext("2d");
    const dpr = window.devicePixelRatio || 1;
    const width = Math.max(1, canvas.clientWidth);
    const height = Math.max(1, canvas.clientHeight);

    if (canvas.width !== Math.floor(width * dpr) || canvas.height !== Math.floor(height * dpr)) {
      canvas.width = Math.floor(width * dpr);
      canvas.height = Math.floor(height * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    }

    const bufferLength = analyser.frequencyBinCount;
    const dataArray = new Uint8Array(bufferLength);
    analyser.getByteFrequencyData(dataArray);

    ctx.clearRect(0, 0, width, height);
    ctx.fillStyle = "rgba(248, 250, 252, 1)";
    ctx.fillRect(0, 0, width, height);

    const gap = 4;
    const barWidth = Math.max(3, Math.floor((width - gap * (bufferLength - 1)) / bufferLength));
    let x = 0;
    for (let i = 0; i < bufferLength; i++) {
      const v = dataArray[i] / 255; // 0..1
      const barH = Math.max(4, v * (height * 0.65));
      const y = (height - barH) / 2;

      ctx.fillStyle = paused ? "#d97706" : recording ? "#dc2626" : "#94a3b8";
      const r = Math.min(8, Math.floor(barWidth / 2));
      roundedRect(ctx, x, y, barWidth, barH, r);
      ctx.fill();

      x += barWidth + gap;
    }

    animationRef.current = requestAnimationFrame(drawWaveform);
  };

  const setupWaveform = (stream) => {
    stopWaveform();

    const audioContext = new (window.AudioContext || window.webkitAudioContext)();
    const source = audioContext.createMediaStreamSource(stream);
    const analyser = audioContext.createAnalyser();

    analyser.fftSize = 64; 
    analyser.smoothingTimeConstant = 0.6;
    source.connect(analyser);
    analyserRef.current = analyser;
    audioContextRef.current = audioContext;

    animationRef.current = requestAnimationFrame(drawWaveform);
  };

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    let rafId = 0;
    const onResize = () => {
      if (animationRef.current) {
        cancelAnimationFrame(animationRef.current);
      }
      rafId = requestAnimationFrame(() => {
        animationRef.current = requestAnimationFrame(drawWaveform);
      });
    };

    const ro = new ResizeObserver(onResize);
    ro.observe(canvas);

    return () => {
      ro.disconnect();
      if (rafId) cancelAnimationFrame(rafId);
    };
    // drawWaveform se mantiene fuera de dependencias para evitar recrear el observer.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const markRecordingStart = async () => {
    const id = activeCallIdRef.current;
    if (!id) return;

    try {
      const response = await apiFetch(`${API_URL}/api/calls/${id}/start`, {
        method: "POST",
        headers: {
          Authorization: `Bearer ${getToken()}`,
        },
      });

      if (!response.ok) return;

      const data = await response.json();
      onRecordingStarted?.(data);
    } catch {
      // La hora exacta de inicio es un detalle informativo — si esto falla,
      // la grabación sigue su curso con la hora que ya tenía la llamada.
    }
  };

  const startRecording = async () => {
    try {
      if (processing) {
        return;
      }

      let id = activeCallIdRef.current;

      if (!id) {
        dispatch({ type: "messageType", value: "info" });
        dispatch({ type: "message", value: "Preparando grabación…" });

        id = await onEnsureCall?.();

        if (!id) {
          dispatch({ type: "messageType", value: "danger" });
          dispatch({ type: "message", value: "No se pudo iniciar la llamada. Intenta de nuevo." });
          return;
        }

        activeCallIdRef.current = id;
      }

      dispatch({ type: "message", value: "" });
      dispatch({ type: "messageType", value: "info" });
      dispatch({ type: "audioUrl", value: "" });
      dispatch({ type: "savedAudioUrl", value: "" });
      dispatch({ type: "savedFilename", value: "" });
      dispatch({ type: "processing", value: false });

      if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        dispatch({ type: "messageType", value: "danger" });
        dispatch({ type: "message", value:
          "El navegador no permite acceso al micrófono en esta conexión."
        });
        return;
      }

      // Mono explícito: el default del navegador a veces toma el micrófono
      // en estéreo, duplicando el tamaño del archivo sin ninguna ganancia
      // real para una grabación de voz.
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: { channelCount: 1 },
      });

      streamRef.current = stream;
      setupWaveform(stream);

      // Se marca justo aquí, ya con permiso de micrófono concedido — es el
      // momento más preciso de "empezar a grabar" que se puede capturar.
      void markRecordingStart();

      const mimeType = MediaRecorder.isTypeSupported("audio/webm;codecs=opus")
        ? "audio/webm;codecs=opus"
        : "audio/webm";

      // Sin audioBitsPerSecond, cada navegador elige su propio default —
      // en algunos puede ser mucho más alto de lo que una grabación de voz
      // necesita (visto en producción: 5.5 minutos pasando de 30MB, el
      // límite de nginx). 32 kbps en mono es voz clara de sobra; a esa
      // tasa, una llamada de una hora pesa ~14MB en vez de cientos.
      const mediaRecorder = new MediaRecorder(stream, {
        mimeType,
        audioBitsPerSecond: 32000,
      });
      mediaRecorderRef.current = mediaRecorder;
      chunksRef.current = [];

      mediaRecorder.ondataavailable = (event) => {
        if (event.data && event.data.size > 0) {
          chunksRef.current.push(event.data);
        }
      };

      mediaRecorder.onstop = () => {
        const chunks = chunksRef.current;
        chunksRef.current = [];
        mediaRecorderRef.current = null;

        if (!isMountedRef.current) {
          return;
        }

        stopWaveform();
        const blob = new Blob(chunks, {
          type: mimeType,
        });
        const url = URL.createObjectURL(blob);

        dispatch({ type: "audioUrl", value: url });
        stopMicrophone();
        void uploadAudio(blob);
      };

      mediaRecorder.start();
      dispatch({ type: "recording", value: true });
      dispatch({ type: "paused", value: false });
      startTimer();
    } catch (error) {
      console.error(error);
      stopMicrophone();
      stopWaveform();
      dispatch({ type: "messageType", value: "danger" });
      dispatch({ type: "message", value:
        "No se pudo activar el micrófono. Verifica los permisos del navegador."
      });
    }
  };

  const pauseRecording = () => {
    try {
      if (mediaRecorderRef.current?.state === "recording") {
        mediaRecorderRef.current.pause();
        dispatch({ type: "paused", value: true });
        stopTimer();

        if (animationRef.current) {
          cancelAnimationFrame(animationRef.current);
          animationRef.current = null;
        }
      }
    } catch (error) {
      console.error(error);
      dispatch({ type: "messageType", value: "danger" });
      dispatch({ type: "message", value: "No se pudo pausar la grabación." });
    }
  };

  const resumeRecording = () => {
    try {
      if (mediaRecorderRef.current?.state === "paused") {
        mediaRecorderRef.current.resume();
        dispatch({ type: "paused", value: false });
        resumeTimer();
        animationRef.current = requestAnimationFrame(drawWaveform);
      }
    } catch (error) {
      console.error(error);
      dispatch({ type: "messageType", value: "danger" });
      dispatch({ type: "message", value: "No se pudo reanudar la grabación." });
    }
  };

  const stopRecording = () => {
    const mediaRecorder = mediaRecorderRef.current;
    if (mediaRecorder && (mediaRecorder.state === "recording" || mediaRecorder.state === "paused") && recording) {
      mediaRecorder.stop();
      dispatch({ type: "recording", value: false });
      dispatch({ type: "paused", value: false });
      dispatch({ type: "processing", value: true });
      onProcessingStarted?.();
      stopTimer();
    }
  };

  const uploadAudio = async (blob) => {
    const id = activeCallIdRef.current;

    if (!id) {
      dispatch({ type: "messageType", value: "danger" });
      dispatch({ type: "message", value: "Registra la llamada antes de guardar el audio." });
      return;
    }

    if (!blob) {
      dispatch({ type: "messageType", value: "warning" });
      dispatch({ type: "message", value: "Graba un audio antes de continuar." });
      return;
    }

    const formData = new FormData();
    formData.append("file", blob, "grabacion.webm");
    const controller = new AbortController();
    uploadAbortControllerRef.current = controller;

    try {
      const response = await apiFetch(
        `${API_URL}/api/calls/${id}/audio`,
        {
          method: "POST",
          headers: {
            Authorization: `Bearer ${getToken()}`,
          },
          body: formData,
        }
      );

      if (!response.ok) {
        const errorBody = await response.json().catch(() => ({}));
        const error = new Error(errorBody.detail || "No fue posible procesar la llamada.");
        error.isServerDetail = Boolean(errorBody.detail);
        throw error;
      }

      const data = await response.json().catch(() => ({}));

      if (isMountedRef.current) {
        dispatch({ type: "audioUrl", value: "" });
        dispatch({ type: "savedAudioUrl", value: `${API_URL}${data.stream_url}` });
        dispatch({ type: "savedFilename", value: data.filename || "grabacion.webm" });
        onAnalysisReady?.(data);
        dispatch({ type: "message", value: "" });
        dispatch({ type: "messageType", value: "info" });
      }
    } catch (error) {
      console.error(error);
      if (isMountedRef.current) {
        dispatch({ type: "messageType", value: "danger" });
        dispatch({
          type: "message",
          value: error.isServerDetail
            ? error.message
            : "No fue posible procesar la llamada. Revisa los datos e inténtalo de nuevo.",
        });
      }
      // Sin esto, isProcessing (en App.jsx) se queda en true para siempre:
      // solo onAnalysisReady lo libera, y eso nunca se dispara si la subida
      // falla — el setter quedaba sin poder grabar la siguiente llamada
      // hasta recargar la página.
      onProcessingFailed?.();
    } finally {
      if (uploadAbortControllerRef.current === controller) {
        uploadAbortControllerRef.current = null;
      }

      if (isMountedRef.current) {
        dispatch({ type: "processing", value: false });
      }
    }
  };

  return (
    <section
      className={`recording-panel content-card recording-card ${
        phase !== "completed" ? "recording-panel-fill" : ""
      }`}
    >
      {(phase === "idle" || phase === "recording" || phase === "paused") && (
        <div className="recorder-header">
          <h3>Grabación de audio</h3>
          <p>Realiza la llamada y graba el audio.</p>
        </div>
      )}

      {(phase === "idle" || phase === "recording" || phase === "paused") && (
        <div className="recorder-stage">
          <button
            type="button"
            className={`recorder-orb ${phase}`}
            onClick={phase === "idle" ? startRecording : undefined}
            disabled={phase !== "idle" || processing || Boolean(savedAudioUrl)}
            aria-label={
              phase === "idle"
                ? "Iniciar grabación"
                : phase === "recording"
                ? "Grabando"
                : "En pausa"
            }
          >
            <span className="recorder-orb-halo" aria-hidden="true" />
            <MicIcon />
          </button>

          {phase === "idle" ? (
            <p className="recorder-hint">Toca para grabar</p>
          ) : (
            <>
              <div className={`recorder-timer ${phase}`} aria-live="polite">
                {formatTime(seconds)}
              </div>

              <div className={`recorder-status ${phase}`}>
                <span className={`recorder-status-dot ${phase}`} aria-hidden="true" />
                {phase === "recording" ? "Grabando..." : "En pausa"}
              </div>

              <canvas ref={canvasRef} className="waveform-canvas" />
            </>
          )}
        </div>
      )}

      {phase === "processing" && (
        <div className="processing-state">
          <span className="processing-spinner" aria-hidden="true" />
          <p className="processing-title">Procesando audio</p>
          <p className="processing-subtitle">
            Generando transcripción y análisis...
          </p>
        </div>
      )}

      {(phase === "recording" || phase === "paused") && (
        <div className="recorder-controls">
          {phase === "recording" ? (
            <>
              <button type="button" className="pill-btn pill-btn-light" onClick={pauseRecording}>
                <PauseIcon /> Pausar
              </button>
              <button type="button" className="pill-btn pill-btn-danger" onClick={stopRecording}>
                <StopIcon /> Detener grabación
              </button>
            </>
          ) : (
            <>
              <button type="button" className="pill-btn pill-btn-primary" onClick={resumeRecording}>
                <PlayIcon /> Reanudar
              </button>
              <button type="button" className="pill-btn pill-btn-danger" onClick={stopRecording}>
                <StopIcon /> Detener grabación
              </button>
            </>
          )}
        </div>
      )}

      {phase === "completed" && (
        <AudioPreview
          streamUrl={savedAudioUrl}
          downloadUrl={`/api/calls/${callId}/audio/download`}
          filename={savedFilename || "grabacion.webm"}
        />
      )}

      {message && (
        <div
          className={`alert alert-${messageType}`}
          role={messageType === "danger" ? "alert" : "status"}
          aria-live="polite"
        >
          {message}
        </div>
      )}
    </section>
  );
}
