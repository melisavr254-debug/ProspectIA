import { useEffect, useRef, useState } from "react";
import { API_URL } from "../config/api";
import { apiFetch, getToken } from "../utils/auth";

function buildProtectedUrl(path) {
  if (/^https?:\/\//i.test(path)) {
    return path;
  }

  return `${API_URL}${path}`;
}

/**
 * Reproduce un audio protegido con Bearer token.
 * Un <audio> nativo no puede mandar ese header, así que el archivo se trae
 * primero con fetch y se expone al reproductor como un blob URL temporal.
 */
export default function ProtectedAudioPlayer({
  streamUrl,
  ariaLabel = "Audio grabado",
}) {
  const [audioUrl, setAudioUrl] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const mountedRef = useRef(true);

  useEffect(() => {
    const controller = new AbortController();
    let objectUrl = "";

    mountedRef.current = true;

    const loadAudio = async () => {
      setLoading(true);
      setError("");
      setAudioUrl("");

      try {
        const response = await apiFetch(buildProtectedUrl(streamUrl), {
          headers: {
            Authorization: `Bearer ${getToken()}`,
          },
          signal: controller.signal,
        });

        if (!response.ok) {
          throw new Error(
            response.status === 401
              ? "Tu sesión expiró. Inicia sesión nuevamente para acceder al audio."
              : "No se pudo cargar el audio.",
          );
        }

        const blob = await response.blob();
        objectUrl = URL.createObjectURL(blob);

        if (!mountedRef.current) {
          URL.revokeObjectURL(objectUrl);
          return;
        }

        setAudioUrl(objectUrl);
      } catch (requestError) {
        if (mountedRef.current && requestError.name !== "AbortError") {
          setError(requestError.message || "No se pudo cargar el audio.");
        }
      } finally {
        if (mountedRef.current) {
          setLoading(false);
        }
      }
    };

    void loadAudio();

    return () => {
      mountedRef.current = false;
      controller.abort();
      if (objectUrl) {
        URL.revokeObjectURL(objectUrl);
      }
    };
  }, [streamUrl]);

  return (
    <div className="protected-audio-player">
      {loading && <p className="protected-audio-status">Cargando audio…</p>}

      {!loading && audioUrl && (
        <audio
          controls
          controlsList="nodownload"
          src={audioUrl}
          aria-label={ariaLabel}
        />
      )}

      {error && <p className="protected-audio-error" role="alert">{error}</p>}
    </div>
  );
}
