import { useEffect, useRef, useState } from "react";
import { API_URL } from "../config/api";
import { apiFetch, getToken } from "../utils/auth";

const getDownloadFilename = (response, fallback) => {
  const disposition = response.headers.get("content-disposition") || "";
  const match = disposition.match(/filename\*?=(?:UTF-8'')?["']?([^;"']+)/i);

  if (!match?.[1]) {
    return fallback;
  }

  try {
    return decodeURIComponent(match[1].trim());
  } catch {
    return match[1].trim();
  }
};

function buildProtectedUrl(path) {
  if (/^https?:\/\//i.test(path)) {
    return path;
  }

  return `${API_URL}${path}`;
}

async function fetchProtectedAudio(path, signal) {
  const response = await apiFetch(buildProtectedUrl(path), {
    headers: {
      Authorization: `Bearer ${getToken()}`,
    },
    signal,
  });

  if (!response.ok) {
    throw new Error(
      response.status === 401
        ? "Tu sesión expiró. Inicia sesión nuevamente para acceder al audio."
        : "No se pudo cargar el audio.",
    );
  }

  return { blob: await response.blob(), response };
}

/**
 * Reproduces and downloads an audio protected with a Bearer token.
 * Native <audio> requests cannot add that header, so the file is first
 * retrieved with fetch and exposed to the player as a short-lived blob URL.
 */
export default function ProtectedAudioPlayer({
  streamUrl,
  downloadUrl,
  filename = "llamada.webm",
  ariaLabel = "Audio grabado",
}) {
  const [audioUrl, setAudioUrl] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [downloading, setDownloading] = useState(false);
  const mountedRef = useRef(true);
  const downloadingRef = useRef(false);

  useEffect(() => {
    const controller = new AbortController();
    let objectUrl = "";

    mountedRef.current = true;

    const loadAudio = async () => {
      setLoading(true);
      setError("");
      setAudioUrl("");

      try {
        const { blob } = await fetchProtectedAudio(streamUrl, controller.signal);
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

  const handleDownload = async () => {
    if (!downloadUrl || downloadingRef.current) {
      return;
    }

    downloadingRef.current = true;
    setDownloading(true);
    setError("");

    // Un audio grande en una conexión lenta puede tardar, pero nunca debe
    // dejar el botón en "Descargando…" para siempre — a los 2 minutos se
    // cancela y se muestra un error en vez de quedarse colgado.
    const controller = new AbortController();
    const timeoutId = window.setTimeout(() => controller.abort(), 120_000);

    try {
      const { blob, response } = await fetchProtectedAudio(downloadUrl, controller.signal);
      const objectUrl = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = objectUrl;
      link.download = getDownloadFilename(response, filename);
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.setTimeout(() => URL.revokeObjectURL(objectUrl), 0);
    } catch (requestError) {
      if (mountedRef.current) {
        setError(
          requestError.name === "AbortError"
            ? "La descarga tardó demasiado y se canceló. Intenta de nuevo."
            : requestError.message || "No se pudo descargar el audio."
        );
      }
    } finally {
      window.clearTimeout(timeoutId);
      downloadingRef.current = false;
      if (mountedRef.current) setDownloading(false);
    }
  };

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

      {downloadUrl && (
        <button
          type="button"
          className="btn-secondary protected-audio-download"
          onClick={handleDownload}
          disabled={loading || downloading}
        >
          {downloading ? "Descargando…" : "Descargar audio"}
        </button>
      )}

      {error && <p className="protected-audio-error" role="alert">{error}</p>}
    </div>
  );
}
