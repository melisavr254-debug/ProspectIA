import { useEffect, useRef, useState } from "react";
import { API_URL } from "../config/api";
import { apiFetch, getToken } from "../utils/auth";

function buildProtectedUrl(path) {
  if (/^https?:\/\//i.test(path)) {
    return path;
  }

  return `${API_URL}${path}`;
}

function getDownloadFilename(response, fallback) {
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
}

// Descarga un archivo protegido con Bearer token: un <a href> normal no
// puede mandar ese header, así que se trae primero con fetch y se expone
// como blob a un <a download> temporal. Compartido por los botones de
// descargar audio y transcripción.
export default function useProtectedDownload(downloadUrl, fallbackFilename) {
  const [downloading, setDownloading] = useState(false);
  const [error, setError] = useState("");
  const mountedRef = useRef(true);
  const downloadingRef = useRef(false);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);

  const download = async () => {
    if (!downloadUrl || downloadingRef.current) {
      return;
    }

    downloadingRef.current = true;
    setDownloading(true);
    setError("");

    // Un archivo grande en una conexión lenta puede tardar, pero nunca debe
    // dejar el botón colgado para siempre — a los 2 minutos se cancela solo.
    const controller = new AbortController();
    const timeoutId = window.setTimeout(() => controller.abort(), 120_000);

    try {
      const response = await apiFetch(buildProtectedUrl(downloadUrl), {
        headers: {
          Authorization: `Bearer ${getToken()}`,
        },
        signal: controller.signal,
      });

      if (!response.ok) {
        throw new Error(
          response.status === 401
            ? "Tu sesión expiró. Inicia sesión nuevamente."
            : "No se pudo descargar el archivo."
        );
      }

      const blob = await response.blob();
      const objectUrl = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = objectUrl;
      link.download = getDownloadFilename(response, fallbackFilename);
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.setTimeout(() => URL.revokeObjectURL(objectUrl), 0);
    } catch (requestError) {
      if (mountedRef.current) {
        setError(
          requestError.name === "AbortError"
            ? "La descarga tardó demasiado y se canceló. Intenta de nuevo."
            : requestError.message || "No se pudo descargar el archivo."
        );
      }
    } finally {
      window.clearTimeout(timeoutId);
      downloadingRef.current = false;
      if (mountedRef.current) setDownloading(false);
    }
  };

  return { download, downloading, error };
}
