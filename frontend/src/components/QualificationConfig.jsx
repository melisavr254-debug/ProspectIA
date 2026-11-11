import { useEffect, useState } from "react";
import { API_URL } from "../config/api";
import { apiFetch, getToken } from "../utils/auth";

const getApiErrorMessage = (data, fallback) => {
  if (typeof data?.detail === "string") {
    return data.detail;
  }

  if (Array.isArray(data?.detail)) {
    return data.detail
      .map((item) => {
        if (typeof item === "string") {
          return item;
        }

        if (typeof item?.msg === "string") {
          return item.msg;
        }

        return null;
      })
      .filter(Boolean)
      .join(". ");
  }

  if (typeof data?.message === "string") {
    return data.message;
  }

  return fallback;
};

export default function QualificationConfig({ onBack }) {
  const [promptText, setPromptText] = useState("");
  const [filtersJson, setFiltersJson] = useState("");
  const [diagnosisTiersJson, setDiagnosisTiersJson] = useState("");
  const [updatedAt, setUpdatedAt] = useState(null);

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [savedMessage, setSavedMessage] = useState("");

  const loadConfig = async (signal) => {
    try {
      setLoading(true);
      setError("");

      const response = await apiFetch(`${API_URL}/api/admin/qualification-config`, {
        signal,
        headers: {
          Authorization: `Bearer ${getToken()}`,
        },
      });

      if (!response.ok) {
        throw new Error("No se pudo cargar la configuración de calificación.");
      }

      const data = await response.json();

      setPromptText(data.prompt_text || "");
      setFiltersJson(JSON.stringify(data.filters ?? [], null, 2));
      setDiagnosisTiersJson(JSON.stringify(data.diagnosis_tiers ?? [], null, 2));
      setUpdatedAt(data.updated_at || null);
    } catch (err) {
      if (err?.name === "AbortError") return;

      setError(err?.message || "No se pudo cargar la configuración de calificación.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    const controller = new AbortController();

    const timer = window.setTimeout(() => {
      void loadConfig(controller.signal);
    }, 0);

    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, []);

  const handleSave = async (event) => {
    event.preventDefault();

    setError("");
    setSavedMessage("");

    let filters;
    let diagnosisTiers;

    try {
      filters = JSON.parse(filtersJson);
    } catch {
      setError("El JSON de filtros no es válido — revisa la sintaxis antes de guardar.");
      return;
    }

    try {
      diagnosisTiers = JSON.parse(diagnosisTiersJson);
    } catch {
      setError("El JSON de bandas de diagnóstico no es válido — revisa la sintaxis antes de guardar.");
      return;
    }

    setSaving(true);

    try {
      const response = await apiFetch(`${API_URL}/api/admin/qualification-config`, {
        method: "PUT",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${getToken()}`,
        },
        body: JSON.stringify({
          prompt_text: promptText,
          filters,
          diagnosis_tiers: diagnosisTiers,
        }),
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(getApiErrorMessage(data, "No se pudo guardar la configuración."));
      }

      setPromptText(data.prompt_text || "");
      setFiltersJson(JSON.stringify(data.filters ?? [], null, 2));
      setDiagnosisTiersJson(JSON.stringify(data.diagnosis_tiers ?? [], null, 2));
      setUpdatedAt(data.updated_at || null);
      setSavedMessage("Configuración guardada. Se aplica desde el siguiente análisis, sin reiniciar nada.");
    } catch (err) {
      setError(err?.message || "No se pudo guardar la configuración.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <section className="settings-section">
      <button type="button" className="back-to-history-btn" onClick={onBack}>
        Volver a configuración
      </button>

      <div className="settings-section-header">
        <div>
          <span className="dashboard-eyebrow">ADMINISTRACIÓN</span>
          <h1>Rúbrica de calificación</h1>
          <p>
            Edita el prompt de análisis y la estructura de filtros/preguntas/diagnóstico
            sin necesidad de tocar el código ni volver a desplegar.
          </p>
        </div>
      </div>

      {error && (
        <div className="settings-error" role="alert" aria-live="polite">
          {error}
        </div>
      )}

      {savedMessage && !error && (
        <div className="settings-success" role="status" aria-live="polite">
          {savedMessage}
        </div>
      )}

      {loading ? (
        <div className="users-table-state">Cargando configuración...</div>
      ) : (
        <form className="qualification-config-form" onSubmit={handleSave}>
          <div className="user-form-field">
            <label htmlFor="prompt-text">Texto del prompt</label>
            <textarea
              id="prompt-text"
              className="config-textarea config-textarea-prompt"
              value={promptText}
              onChange={(event) => setPromptText(event.target.value)}
              required
            />
          </div>

          <div className="user-form-field">
            <label htmlFor="filters-json">
              Filtros (JSON: nombre y cantidad de preguntas por filtro)
            </label>
            <textarea
              id="filters-json"
              className="config-textarea config-textarea-json"
              value={filtersJson}
              onChange={(event) => setFiltersJson(event.target.value)}
              spellCheck={false}
              required
            />
          </div>

          <div className="user-form-field">
            <label htmlFor="diagnosis-tiers-json">
              Bandas de diagnóstico (JSON: deben cubrir de 0 hasta el total de preguntas, sin huecos ni traslapes)
            </label>
            <textarea
              id="diagnosis-tiers-json"
              className="config-textarea config-textarea-json"
              value={diagnosisTiersJson}
              onChange={(event) => setDiagnosisTiersJson(event.target.value)}
              spellCheck={false}
              required
            />
          </div>

          {updatedAt && (
            <p className="qualification-config-updated-at">
              Última actualización: {new Date(updatedAt).toLocaleString("es-MX")}
            </p>
          )}

          <div className="user-form-actions">
            <button type="submit" className="settings-primary-button" disabled={saving}>
              {saving ? "Guardando…" : "Guardar cambios"}
            </button>
          </div>
        </form>
      )}
    </section>
  );
}
