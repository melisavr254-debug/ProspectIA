import { useEffect, useRef, useState } from "react";
import { API_URL } from "../config/api";

const formatTime = (value) => {
  const minutes = Math.floor(value / 60);
  const secs = value % 60;

  return `${String(minutes).padStart(2, "0")}:${String(secs).padStart(
    2,
    "0"
  )}`;
};

const sanitizeFilename = (value) => {
  return (value || "prospecto")
    .trim()
    .replace(/\s+/g, "_")
    .replace(/[^a-zA-Z0-9_-]/g, "")
    .substring(0, 60);
};

export default function AudioRecorder({
  callId,
  prospectName,
  onProcessingStarted,
  onAnalysisReady,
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

  const [recording, setRecording] = useState(false);
  const [audioUrl, setAudioUrl] = useState("");
  const [savedAudioUrl, setSavedAudioUrl] = useState("");
  const [transcriptionDownloadUrl, setTranscriptionDownloadUrl] = useState("");
  const [processing, setProcessing] = useState(false);
  const [message, setMessage] = useState("");
  const [messageType, setMessageType] = useState("info");
  const [seconds, setSeconds] = useState(0);

  const phase = recording
    ? "recording"
    : processing
    ? "processing"
    : savedAudioUrl
    ? "completed"
    : "idle";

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

  const startTimer = () => {
    setSeconds(0);
    stopTimer();

    intervalRef.current = setInterval(() => {
      setSeconds((prev) => prev + 1);
    }, 1000);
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
      if (mediaRecorder?.state === "recording") {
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
  }, []);

  const startRecording = async () => {
    try {
      if (processing) {
        return;
      }

      if (!callId) {
        setMessageType("danger");
        setMessage("Primero registra la llamada para iniciar la grabación.");
        return;
      }

      setMessage("");
      setMessageType("info");
      setAudioUrl("");
      setSavedAudioUrl("");
      setProcessing(false);

      if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        setMessageType("danger");
        setMessage(
          "El navegador no permite acceso al micrófono en esta conexión."
        );
        return;
      }

      const stream = await navigator.mediaDevices.getUserMedia({
        audio: true,
      });

      streamRef.current = stream;
      setupWaveform(stream);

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

        setAudioUrl(url);
        stopMicrophone();
        void uploadAudio(blob);
      };

      mediaRecorder.start();
      setRecording(true);
      startTimer();
    } catch (error) {
      console.error(error);
      stopMicrophone();
      stopWaveform();
      setMessageType("danger");
      setMessage(
        "No se pudo activar el micrófono. Verifica los permisos del navegador."
      );
    }
  };

  const stopRecording = () => {
    if (mediaRecorderRef.current?.state === "recording" && recording) {
      mediaRecorderRef.current.stop();
      setRecording(false);
      setProcessing(true);
      onProcessingStarted?.();
      stopTimer();
    }
  };

  const uploadAudio = async (blob) => {
    if (!callId) {
      setMessageType("danger");
      setMessage("Registra la llamada antes de guardar el audio.");
      return;
    }

    if (!blob) {
      setMessageType("warning");
      setMessage("Graba un audio antes de continuar.");
      return;
    }

    const formData = new FormData();
    formData.append("file", blob, "grabacion.webm");
    const controller = new AbortController();
    uploadAbortControllerRef.current = controller;

    try {
      const response = await fetch(`${API_URL}/api/calls/${callId}/audio`, {
        method: "POST",
        body: formData,
        signal: controller.signal,
      });

      if (!response.ok) {
        let errorMessage = "Error al enviar el audio";

        try {
          const errorData = await response.json();
          if (errorData?.detail) {
            errorMessage = errorData.detail;
          }
        } catch {
        }

        throw new Error(errorMessage);
      }

      const data = await response.json().catch(() => ({}));

      if (isMountedRef.current) {
        setAudioUrl("");
        setSavedAudioUrl(`${API_URL}${data.stream_url}`);
        setTranscriptionDownloadUrl(data.transcription_download_url || "");
        onAnalysisReady?.(data);
        setMessage("");
        setMessageType("info");
      }
    } catch (error) {
      console.error(error);
      if (isMountedRef.current) {
        setMessageType("danger");
        setMessage(`No se pudo guardar el audio: ${error.message}`);
      }
    } finally {
      if (uploadAbortControllerRef.current === controller) {
        uploadAbortControllerRef.current = null;
      }

      if (isMountedRef.current) {
        setProcessing(false);
      }
    }
  };

  const handleDownloadTranscription = async () => {
    if (!transcriptionDownloadUrl) {
      return;
    }

    try {
      const response = await fetch(`${API_URL}${transcriptionDownloadUrl}`);
      if (!response.ok) {
        throw new Error("No se pudo descargar la transcripción.");
      }

      const text = await response.text();
      const blob = new Blob([text], { type: "text/plain;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      const timestamp = new Date().toISOString().slice(0, 10);
      const fileName = sanitizeFilename(prospectName);
      link.href = url;
      link.download = `${fileName}_${timestamp}.txt`;
      link.click();
      URL.revokeObjectURL(url);
    } catch (error) {
      console.error(error);
      setMessageType("danger");
      setMessage("No se pudo descargar la transcripción.");
    }
  };

  return (
    <section className="recording-panel content-card recording-card">
      {(phase === "idle" || phase === "recording") && (
        <div className="waveform-shell compact">
          <div className="waveform-title-row">
            <p className="waveform-title">Grabación de audio</p>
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
          >
            ▶
          </button>
        ) : phase === "recording" ? (
          <button type="button" className="control-btn stop" onClick={stopRecording}>
            ■
          </button>
        ) : null}
      </div>

      {phase === "completed" && (
        <section className="preview-card">
          <div className="preview-card-header compact-preview-header">
            <div>
              <h3>Audio Grabado</h3>
            </div>
          </div>

          <audio controls src={savedAudioUrl || audioUrl} />
        </section>
      )}

      {message && <div className={`alert alert-${messageType}`}>{message}</div>}
    </section>
  );
}
