import { useRef, useState } from "react";

export default function AudioRecorder({ callId }) {
  const mediaRecorderRef = useRef(null);
  const chunksRef = useRef([]);
  const streamRef = useRef(null);

  const [recording, setRecording] = useState(false);
  const [audioBlob, setAudioBlob] = useState(null);
  const [audioUrl, setAudioUrl] = useState("");
  const [message, setMessage] = useState("");
  const [seconds, setSeconds] = useState(0);
  const intervalRef = useRef(null);

  const formatTime = (value) => {
    const minutes = Math.floor(value / 60);
    const secs = value % 60;
    return `${String(minutes).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
  };

  const startTimer = () => {
    setSeconds(0);
    intervalRef.current = setInterval(() => {
      setSeconds((prev) => prev + 1);
    }, 1000);
  };

  const stopTimer = () => {
    clearInterval(intervalRef.current);
  };

  const startRecording = async () => {
    try {
      if (!callId) {
        setMessage("Primero debes registrar la llamada.");
        return;
      }

      setMessage("");
      setAudioBlob(null);
      setAudioUrl("");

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
        setMessage("Grabación generada correctamente.");

        streamRef.current?.getTracks().forEach((track) => track.stop());
      };

      mediaRecorder.start();
      setRecording(true);
      startTimer();
      setMessage("Grabando audio...");
    } catch (error) {
      console.error(error);
      setMessage("No se pudo acceder al micrófono. Revisa los permisos del navegador.");
    }
  };

  const stopRecording = () => {
    if (mediaRecorderRef.current && recording) {
      mediaRecorderRef.current.stop();
      setRecording(false);
      stopTimer();
    }
  };

  const uploadAudio = async () => {
    if (!callId) {
      setMessage("Primero debes registrar la llamada.");
      return;
    }

    if (!audioBlob) {
      setMessage("Primero debes grabar un audio.");
      return;
    }

    const formData = new FormData();
    formData.append("file", audioBlob, "grabacion.webm");

    try {
      setMessage("Enviando audio al backend...");

      const response = await fetch(
        `http://127.0.0.1:8000/api/calls/${callId}/audio`,
        {
          method: "POST",
          body: formData,
        }
      );

      if (!response.ok) {
        throw new Error("Error al enviar el audio");
      }

      const data = await response.json();

      setMessage(`Audio guardado y vinculado correctamente: ${data.filename}`);
    } catch (error) {
      console.error(error);
      setMessage("No se pudo enviar el audio al backend.");
    }
  };

  return (
    <section className="recording-card">
      <h2>Grabación de audio</h2>

      <div className={`recording-badge ${recording ? "active" : ""}`}>
        {recording ? "GRABANDO" : "LISTO PARA GRABAR"}
      </div>

      <div className="timer">{formatTime(seconds)}</div>

      <div className="recorder-controls">
        {!recording ? (
          <button className="control-btn play" onClick={startRecording}>
            ▶
          </button>
        ) : (
          <button className="control-btn stop" onClick={stopRecording}>
            ■
          </button>
        )}
      </div>

      <div className="info-box">
        El audio se grabará directamente desde el navegador. Al finalizar, será enviado
        al backend para almacenamiento y posterior transcripción.
      </div>

      {audioUrl && (
        <div className="audio-preview">
          <p>Vista previa del audio grabado</p>
          <audio controls src={audioUrl}></audio>
        </div>
      )}

      <button className="btn-primary full" onClick={uploadAudio} disabled={!audioBlob}>
        Finalizar y procesar audio
      </button>

      {message && <p className="status-message">{message}</p>}
    </section>
  );
}