import { useRef, useState } from "react";

const API_URL = "http://127.0.0.1:8000";

export default function AudioRecorder({ callId }) {
  const mediaRecorderRef = useRef(null);
  const chunksRef = useRef([]);
  const streamRef = useRef(null);
  const intervalRef = useRef(null);

  const [recording, setRecording] = useState(false);
  const [audioBlob, setAudioBlob] = useState(null);
  const [audioUrl, setAudioUrl] = useState("");
  const [mp3StreamUrl, setMp3StreamUrl] = useState("");
  const [mp3DownloadUrl, setMp3DownloadUrl] = useState("");
  const [mp3Filename, setMp3Filename] = useState("");
  const [message, setMessage] = useState("");
  const [messageType, setMessageType] = useState("info");
  const [seconds, setSeconds] = useState(0);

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

  const startRecording = async () => {
    try {
      if (!callId) {
        setMessageType("danger");
        setMessage("Registra la llamada antes de iniciar la grabación.");
        return;
      }

      setMessage("");
      setAudioBlob(null);
      setAudioUrl("");
      setMp3StreamUrl("");
      setMp3DownloadUrl("");
      setMp3Filename("");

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
        setMessage("Audio listo para revisión.");

        stopMicrophone();
      };

      mediaRecorder.start();
      setRecording(true);
      startTimer();

      setMessageType("info");
      setMessage("Grabación en curso.");
    } catch (error) {
      console.error(error);
      setMessageType("danger");
      setMessage(
        "No fue posible acceder al micrófono. Revisa los permisos del navegador."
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
    setAudioUrl("");
    setMp3StreamUrl("");
    setMp3DownloadUrl("");
    setMp3Filename("");
    setSeconds(0);
    setMessageType("info");
    setMessage("Puedes iniciar una nueva grabación.");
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

    /*
      El navegador genera audio WebM mediante MediaRecorder.
      El backend lo convierte a MP3 y lo asocia con la llamada registrada.
    */
    formData.append("file", audioBlob, "grabacion.webm");

    try {
      setMessageType("info");
      setMessage("Guardando audio de la llamada...");

      const response = await fetch(`${API_URL}/api/calls/${callId}/audio`, {
        method: "POST",
        body: formData,
      });

      if (!response.ok) {
        throw new Error("Error al enviar el audio");
      }

      const data = await response.json();

      setMp3StreamUrl(`${API_URL}${data.stream_url}`);
      setMp3DownloadUrl(`${API_URL}${data.download_url}`);
      setMp3Filename(data.filename);

      setMessageType("success");
      setMessage("Audio MP3 asociado correctamente a la llamada.");
    } catch (error) {
      console.error(error);
      setMessageType("danger");
      setMessage("No fue posible guardar el audio. Intenta nuevamente.");
    }
  };

  return (
    <section className="recording-card">
      <h2>Grabación de audio</h2>

      <div className={`recording-badge ${recording ? "active" : ""}`}>
        {recording
          ? "GRABANDO"
          : mp3StreamUrl
          ? "MP3 GUARDADO"
          : audioBlob
          ? "AUDIO GENERADO"
          : "LISTO PARA GRABAR"}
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
        El audio se graba inicialmente desde el navegador. Al finalizar, será
        enviado al backend, convertido a MP3 y asociado con la llamada registrada.
      </div>

      {audioUrl && !mp3StreamUrl && (
        <div className="audio-preview">
          <p>Vista previa antes de guardar</p>

          <audio
            controls
            controlsList="nodownload"
            src={audioUrl}
          ></audio>

          <button className="btn-secondary" onClick={resetRecording}>
            Regrabar audio
          </button>
        </div>
      )}

      {mp3StreamUrl && (
        <div className="audio-preview">
          <p>Audio MP3 guardado</p>

          <audio
            controls
            controlsList="nodownload"
            src={mp3StreamUrl}
          ></audio>

          <a
            className="btn-secondary download-link"
            href={mp3DownloadUrl}
            download={mp3Filename}
          >
            Descargar MP3
          </a>
        </div>
      )}

      <button
        className="btn-primary full"
        onClick={uploadAudio}
        disabled={!audioBlob || recording || Boolean(mp3StreamUrl)}
      >
        {mp3StreamUrl ? "Audio procesado" : "Finalizar y procesar audio"}
      </button>

      {message && <div className={`alert alert-${messageType}`}>{message}</div>}
    </section>
  );
}