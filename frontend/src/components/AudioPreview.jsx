import ProtectedAudioPlayer from "./ProtectedAudioPlayer";
import useProtectedDownload from "../hooks/useProtectedDownload";

// El reproductor nativo <audio> no se puede encoger lo suficiente en
// pantallas angostas como para compartir fila con un botón — por eso el
// botón de descargar vive en el encabezado, junto al título, en vez de al
// lado del reproductor (que así siempre tiene su propia fila completa).
export default function AudioPreview({
  streamUrl,
  downloadUrl,
  filename,
  transcriptionDownloadUrl = null,
  title = "Audio Grabado",
}) {
  const { download, downloading, error: downloadError } = useProtectedDownload(
    downloadUrl,
    filename
  );
  const {
    download: downloadTranscription,
    downloading: downloadingTranscription,
    error: transcriptionError,
  } = useProtectedDownload(transcriptionDownloadUrl, "transcripcion.txt");

  return (
    <section className="preview-card">
      <div className="preview-card-header compact-preview-header">
        <div>
          <h3>{title}</h3>
        </div>

        <button
          type="button"
          className="icon-action-btn"
          onClick={download}
          disabled={downloading}
          aria-label={downloading ? "Descargando audio…" : "Descargar audio"}
          title={downloading ? "Descargando audio…" : "Descargar audio"}
        >
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
            <path d="M12 3v10" stroke="#0f172a" strokeWidth="1.6" strokeLinecap="round" />
            <path d="m8 9 4 4 4-4" stroke="#0f172a" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
            <path d="M5 15v2a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-2" stroke="#0f172a" strokeWidth="1.6" strokeLinecap="round" />
          </svg>
        </button>
      </div>

      <ProtectedAudioPlayer streamUrl={streamUrl} />

      {transcriptionDownloadUrl && (
        <button
          type="button"
          className="audio-preview-transcription-link"
          onClick={downloadTranscription}
          disabled={downloadingTranscription}
        >
          {downloadingTranscription ? "Descargando transcripción…" : "Ver transcripción"}
        </button>
      )}

      {downloadError && (
        <p className="protected-audio-error" role="alert">
          {downloadError}
        </p>
      )}

      {transcriptionError && (
        <p className="protected-audio-error" role="alert">
          {transcriptionError}
        </p>
      )}
    </section>
  );
}
