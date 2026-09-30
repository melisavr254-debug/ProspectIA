import { useEffect, useReducer, useRef } from "react";
import { API_URL } from "../config/api";
import { apiFetch, getToken } from "../utils/auth";
import ProtectedAudioPlayer from "./ProtectedAudioPlayer";

const formatTime = (value) => {
  const minutes = Math.floor(value / 60);
  const secs = value % 60;

  return `${String(minutes).padStart(2, "0")}:${String(secs).padStart(
    2,
    "0"
  )}`;
};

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

      ctx.fillStyle = recording ? "#0f766e" : "#94a3b8";
      // Rounded rect helper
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

      const stream = await navigator.mediaDevices.getUserMedia({
        audio: true,
      });

      streamRef.current = stream;
      setupWaveform(stream);

      // Se marca justo aquí, ya con permiso de micrófono concedido — es el
      // momento más preciso de "empezar a grabar" que se puede capturar.
      void markRecordingStart();

      const mimeType = MediaRecorder.isTypeSupported("audio/webm;codecs=opus")
        ? "audio/webm;codecs=opus"
        : "audio/webm";

      const mediaRecorder = new MediaRecorder(stream, { mimeType });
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
    <section className="recording-panel content-card recording-card">
      {(phase === "idle" || phase === "recording" || phase === "paused") && (
        <div className="waveform-shell compact">
          <div className="waveform-title-row">
            <p className="waveform-title">
              Grabación de audio{phase === "paused" && " — en pausa"}
            </p>
          </div>

          <div className="recording-timer-center" aria-live="polite">
            {phase === "recording" && <span className="recording-dot" aria-hidden="true" />}
            <span className="timer">{formatTime(seconds)}</span>
          </div>

          <canvas ref={canvasRef} className="waveform-canvas" />
        </div>
      )}

      {phase === "processing" && (
        <div className="processing-state">
          <p className="processing-title">Procesando audio</p>
          <p className="processing-subtitle">
            Generando transcripción y análisis...
          </p>
          <div className="processing-meter">
            <div className="processing-bar" />
          </div>
        </div>
      )}

      <div className="recorder-controls">
        {phase === "idle" ? (
          <button
            type="button"
            className="control-btn play"
            onClick={startRecording}
            disabled={processing || Boolean(savedAudioUrl)}
            aria-label="Iniciar grabación"
          >
            ▶
          </button>
        ) : phase === "recording" ? (
          <>
            <button type="button" className="control-btn pause" onClick={pauseRecording} aria-label="Pausar grabación">
              ⏸
            </button>
            <button type="button" className="control-btn stop" onClick={stopRecording} aria-label="Detener grabación">
              ■
            </button>
          </>
        ) : phase === "paused" ? (
          <>
            <button type="button" className="control-btn play" onClick={resumeRecording} aria-label="Reanudar grabación">
              ▶
            </button>
            <button type="button" className="control-btn stop" onClick={stopRecording} aria-label="Detener grabación">
              ■
            </button>
          </>
        ) : null}
      </div>

      {phase === "completed" && (
        <section className="preview-card">
          <div className="preview-card-header compact-preview-header">
            <div>
              <h3>Audio Grabado</h3>
            </div>
          </div>

          <ProtectedAudioPlayer
            streamUrl={savedAudioUrl}
            downloadUrl={`/api/calls/${callId}/audio/download`}
            filename={savedFilename || "grabacion.webm"}
          />
        </section>
      )}

      {message && <div className={`alert alert-${messageType}`}>{message}</div>}
    </section>
  );
}
