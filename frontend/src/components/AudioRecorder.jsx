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

export default function AudioRecorder({
  callId,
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
  const [processing, setProcessing] = useState(false);
  const [message, setMessage] = useState("");
  const [messageType, setMessageType] = useState("info");
  const [seconds, setSeconds] = useState(0);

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
    const width = canvas.clientWidth;
    const height = canvas.clientHeight;
    const dpr = window.devicePixelRatio || 1;

    canvas.width = width * dpr;
    canvas.height = height * dpr;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

    const bufferLength = analyser.fftSize;
    const dataArray = new Uint8Array(bufferLength);
    analyser.getByteTimeDomainData(dataArray);

    ctx.clearRect(0, 0, width, height);
    ctx.fillStyle = "rgba(238, 243, 248, 0.9)";
    ctx.fillRect(0, 0, width, height);

    ctx.lineWidth = 2;
    ctx.strokeStyle = recording ? "#0f766e" : "#64748b";
    ctx.beginPath();

    const sliceWidth = width / bufferLength;
    let x = 0;

    for (let i = 0; i < bufferLength; i += 1) {
      const v = dataArray[i] / 128.0;
      const y = (v * height) / 2;

      if (i === 0) {
        ctx.moveTo(x, y);
      } else {
        ctx.lineTo(x, y);
      }

      x += sliceWidth;
    }

    ctx.lineTo(width, height / 2);
    ctx.stroke();
    animationRef.current = requestAnimationFrame(drawWaveform);
  };

  const setupWaveform = (stream) => {
    stopWaveform();

    const audioContext = new AudioContext();
    const source = audioContext.createMediaStreamSource(stream);
    const analyser = audioContext.createAnalyser();

    analyser.fftSize = 2048;
    source.connect(analyser);
    analyserRef.current = analyser;
    audioContextRef.current = audioContext;

    animationRef.current = requestAnimationFrame(drawWaveform);
  };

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
      setAudioUrl("");
      setSavedAudioUrl("");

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

        setMessageType("info");
        setMessage("Guardando audio y generando transcripción...");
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
      setMessageType("info");
      setMessage("Generando transcripción...");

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
          // Fall back to the default error message when the server returns no JSON.
        }

        throw new Error(errorMessage);
      }

      const data = await response.json().catch(() => ({}));

      if (isMountedRef.current) {
        setAudioUrl("");
        setSavedAudioUrl(`${API_URL}${data.stream_url}`);
        onAnalysisReady?.(data);

        const isPartialFailure = data?.summary?.status === "analysis_failed";
        setMessageType(isPartialFailure ? "warning" : "success");
        setMessage(
          isPartialFailure
            ? "Audio y transcripción guardados, pero no fue posible generar el análisis con IA."
            : "La grabación se procesó correctamente."
        );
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

  return (
    <section className="recording-panel content-card recording-card">
      <div className="recording-card-header">
        <div>
          <p className="recording-card-label">Grabación de audio</p>
          <div className={`recording-badge ${recording ? "active" : ""}`}>
            {recording
              ? "● GRABANDO"
              : processing
              ? "● PROCESANDO"
              : savedAudioUrl
              ? "AUDIO PROCESADO"
              : audioUrl
              ? "AUDIO DISPONIBLE"
              : "LISTO PARA GRABAR"}
          </div>
        </div>

        <div className="recording-meta">
          <span className="recording-meta-label">Duración</span>
          <strong className="timer">{formatTime(seconds)}</strong>
        </div>
      </div>

      <div className="waveform-shell">
        <canvas ref={canvasRef} className="waveform-canvas" />
        <p className="waveform-label">
          {recording
            ? "Escuchando tu voz en tiempo real"
            : processing
            ? "Procesando audio..."
            : "Visualización en vivo de la grabación"}
        </p>
      </div>

      {processing && (
        <div className="processing-meter">
          <div className="processing-bar" />
        </div>
      )}

      <div className="recorder-controls">
        {!recording ? (
          <button
            type="button"
            className="control-btn play"
            onClick={startRecording}
            disabled={processing || Boolean(savedAudioUrl)}
          >
            ▶
          </button>
        ) : (
          <button type="button" className="control-btn stop" onClick={stopRecording}>
            ■
          </button>
        )}
      </div>

      {(audioUrl || savedAudioUrl) && (
        <section className="preview-card">
          <div className="preview-card-header">
            <div>
              <h3>Audio grabado</h3>
              <p>
                {savedAudioUrl
                  ? "Este audio ya fue guardado y está listo para reproducir."
                  : "Vista previa local del audio antes de completar el análisis."}
              </p>
            </div>
            {(savedAudioUrl || audioUrl) && (
              <a
                className="btn-secondary"
                href={savedAudioUrl || audioUrl}
                download
              >
                Descargar
              </a>
            )}
          </div>

          <audio controls src={savedAudioUrl || audioUrl} />
        </section>
      )}

      {message && <div className={`alert alert-${messageType}`}>{message}</div>}
    </section>
  );
}
