import { useEffect, useRef, useState } from "react";
import { API_URL } from "../config/api";

export default function AudioRecorder({ callId, onAudioSaved }) {
  const mediaRecorderRef = useRef(null);
  const chunksRef = useRef([]);
  const streamRef = useRef(null);
  const intervalRef = useRef(null);

  const [recording, setRecording] = useState(false);
  const [audioBlob, setAudioBlob] = useState(null);
  const [audioUrl, setAudioUrl] = useState("");
  const [savedAudioUrl, setSavedAudioUrl] = useState("");
  const [message, setMessage] = useState("");
  const [messageType, setMessageType] = useState("info");
  const [seconds, setSeconds] = useState(0);

  useEffect(() => {
    return () => {
      if (audioUrl) URL.revokeObjectURL(audioUrl);
    };
  }, [audioUrl]);

  const formatTime = (value) => {
    const minutes = Math.floor(value / 60);
    const secs = value % 60;

    return `${String(minutes).padStart(2, "0")}:${String(secs).padStart(
      2,
      "0"
    )}`;
  };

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
    return () => {
      stopTimer();
      stopMicrophone();
    };
  }, []);

  const startRecording = async () => {
    try {
      if (!callId) {
        setMessageType("danger");
        setMessage("Primero registra la llamada para iniciar la grabación.");
        return;
      }

      setMessage("");
      setAudioBlob(null);
      if (audioUrl) URL.revokeObjectURL(audioUrl);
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
        const blob = new Blob(chunksRef.current, {
          type: mimeType,
        });

        const url = URL.createObjectURL(blob);

        setAudioBlob(blob);
        setAudioUrl(url);
        setMessageType("success");
        setMessage("Audio disponible para revisión.");

        stopMicrophone();
      };

      mediaRecorder.start();
      setRecording(true);
      startTimer();

      setMessage("");
    } catch (error) {
      console.error(error);
      setMessageType("danger");
      setMessage(
        "No se pudo activar el micrófono. Verifica los permisos del navegador."
      );
    }
  };

  const stopRecording = () => {
    if (mediaRecorderRef.current && recording) {
      mediaRecorderRef.current.stop();
      setRecording(false);
      stopTimer();
    }
  };

  const resetRecording = () => {
    if (recording) {
      stopRecording();
    }

    setAudioBlob(null);
    if (audioUrl) URL.revokeObjectURL(audioUrl);
    setAudioUrl("");
    setSavedAudioUrl("");
    setSeconds(0);
    setMessageType("info");
    setMessage("Puedes realizar una nueva grabación.");
  };

  const uploadAudio = async () => {
    if (!callId) {
      setMessageType("danger");
      setMessage("Registra la llamada antes de guardar el audio.");
      return;
    }

    if (!audioBlob) {
      setMessageType("warning");
      setMessage("Graba un audio antes de continuar.");
      return;
    }

    const formData = new FormData();
    formData.append("file", audioBlob, "grabacion.webm");

    try {
      setMessageType("info");
      setMessage("Almacenando audio...");

      const response = await fetch(`${API_URL}/api/calls/${callId}/audio`, {
        method: "POST",
        body: formData,
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "Error al enviar el audio");
      }

      setSavedAudioUrl(`${API_URL}${data.stream_url}`);

      setMessageType("success");
      setMessage("La grabación se guardó correctamente.");
      onAudioSaved?.();
    } catch (error) {
      console.error(error);
      setMessageType("danger");
      setMessage(`No se pudo guardar el audio: ${error.message}`);
    }
  };

  return (
    <section className="recording-panel content-card">
      <h2>Grabación de audio</h2>

      <div className={`recording-badge ${recording ? "active" : ""}`}>
        {recording
          ? "● GRABANDO"
          : audioBlob
          ? "AUDIO DISPONIBLE"
          : "LISTO PARA GRABAR"}
      </div>

      <div className="timer">{formatTime(seconds)}</div>

      <div className="recorder-controls">
        {!recording ? (
          <button type="button" className="control-btn play" onClick={startRecording}>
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

          <button type="button" className="btn-secondary" onClick={resetRecording}>
            Volver a grabar
          </button>
        </div>
      )}

      {savedAudioUrl && (
        <div className="audio-preview">
          <p>Audio guardado en backend</p>

          <audio controls src={savedAudioUrl}></audio>
        </div>
      )}

      <button
        className="btn-primary full"
        type="button"
        onClick={uploadAudio}
        disabled={!audioBlob || recording || Boolean(savedAudioUrl)}
      >
        {savedAudioUrl ? "Audio guardado" : "Guardar grabación"}
      </button>

      {message && <div className={`alert alert-${messageType}`}>{message}</div>}
    </section>
  );
}
