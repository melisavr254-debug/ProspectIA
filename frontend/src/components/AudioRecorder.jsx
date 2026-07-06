import { useRef, useState } from "react";

export default function AudioRecorder() {
  const mediaRecorderRef = useRef(null);
  const chunksRef = useRef([]);
  const streamRef = useRef(null);

  const [recording, setRecording] = useState(false);
  const [audioBlob, setAudioBlob] = useState(null);
  const [audioUrl, setAudioUrl] = useState("");
  const [message, setMessage] = useState("");

  const startRecording = async () => {
    try {
      setMessage("");
      setAudioBlob(null);
      setAudioUrl("");

      const stream = await navigator.mediaDevices.getUserMedia({
        audio: true,
      });

      streamRef.current = stream;

      const mediaRecorder = new MediaRecorder(stream);
      mediaRecorderRef.current = mediaRecorder;
      chunksRef.current = [];

      mediaRecorder.ondataavailable = (event) => {
        if (event.data && event.data.size > 0) {
          chunksRef.current.push(event.data);
        }
      };

      mediaRecorder.onstop = () => {
        const blob = new Blob(chunksRef.current, {
          type: "audio/webm",
        });

        const url = URL.createObjectURL(blob);

        setAudioBlob(blob);
        setAudioUrl(url);
        setMessage("Grabación generada correctamente.");

        streamRef.current?.getTracks().forEach((track) => track.stop());
      };

      mediaRecorder.start();
      setRecording(true);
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
    }
  };

  const uploadAudio = async () => {
    if (!audioBlob) {
      setMessage("Primero debes grabar un audio.");
      return;
    }

    const formData = new FormData();
    formData.append("file", audioBlob, "grabacion.webm");

    try {
      setMessage("Enviando audio al backend...");

      const response = await fetch("http://127.0.0.1:8000/api/audios/upload", {
        method: "POST",
        body: formData,
      });

      if (!response.ok) {
        throw new Error("Error al enviar el audio");
      }

      const data = await response.json();

      setMessage(`Audio guardado correctamente: ${data.filename}`);
    } catch (error) {
      console.error(error);
      setMessage("No se pudo enviar el audio al backend.");
    }
  };

  return (
    <section style={{ padding: "24px", maxWidth: "700px" }}>
      <h2>Módulo de grabación de audio</h2>

      <p>
        Este módulo permite grabar audio desde el navegador y enviarlo al backend
        para su almacenamiento.
      </p>

      <div style={{ marginBottom: "16px" }}>
        {!recording ? (
          <button onClick={startRecording}>
            Iniciar grabación
          </button>
        ) : (
          <button onClick={stopRecording}>
            Detener grabación
          </button>
        )}
      </div>

      {audioUrl && (
        <div style={{ marginBottom: "16px" }}>
          <p>Vista previa del audio grabado:</p>
          <audio controls src={audioUrl}></audio>
        </div>
      )}

      <button onClick={uploadAudio} disabled={!audioBlob}>
        Guardar audio en backend
      </button>

      {message && (
        <p style={{ marginTop: "16px" }}>
          {message}
        </p>
      )}
    </section>
  );
}