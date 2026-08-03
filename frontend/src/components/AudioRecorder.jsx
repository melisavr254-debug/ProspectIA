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

  const [recording, setRecording] = useState(false);
  const [audioUrl, setAudioUrl] = useState("");
  const [savedAudioUrl, setSavedAudioUrl] = useState("");
  const [processing, setProcessing] = useState(false);
  const [message, setMessage] = useState("");
  const [messageType, setMessageType] = useState("info");
  const [seconds, setSeconds] = useState(0);

  useEffect(() => {
    return () => {
      if (audioUrl) URL.revokeObjectURL(audioUrl);
    };
  }, [audioUrl]);

  const startTimer = () => {
    setSeconds(0);

    intervalRef.current = setInterval(() => {
      setSeconds((prev) => prev + 1);
    }, 1000);
  };

  const stopTimer = () => {
    if (intervalRef.current) {
      clearInterval(intervalRef.current);
      intervalRef.current = null;
    }
  };

  const stopMicrophone = () => {
    streamRef.current?.getTracks().forEach((track) => track.stop());
    streamRef.current = null;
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

      setMessage("");
    } catch (error) {
      console.error(error);
      stopMicrophone();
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
        // The server copy is now the preview source, so release the local Blob.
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
    <section className="recording-panel content-card">
      <h2>Grabación de audio</h2>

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

      <div className="timer">{formatTime(seconds)}</div>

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

      {audioUrl && !savedAudioUrl && (
        <div className="audio-preview">
          <audio controls src={audioUrl}></audio>
        </div>
      )}

      {savedAudioUrl && (
        <div className="audio-preview">
          <audio controls src={savedAudioUrl}></audio>
        </div>
      )}

      {message && <div className={`alert alert-${messageType}`}>{message}</div>}
    </section>
  );
}
