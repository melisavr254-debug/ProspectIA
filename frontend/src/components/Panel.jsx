import { useEffect, useState } from "react";
import { API_URL } from "../config/api";
import { apiFetch, getToken } from "../utils/auth";

const COMMON_SVG_PROPS = {
  viewBox: "0 0 24 24",
  fill: "none",
  stroke: "currentColor",
  strokeWidth: "1.8",
  strokeLinecap: "round",
  strokeLinejoin: "round",
  width: 24,
  height: 24,
};

const DashboardIcon = ({ name }) => {

  switch (name) {
    case "calls":
      return (
        <svg {...COMMON_SVG_PROPS}>
          <rect x="4" y="3" width="16" height="18" rx="2" />
          <path d="M8 7h8" />
          <path d="M8 11h2" />
          <path d="M14 11h2" />
          <path d="M8 15h2" />
          <path d="M14 15h2" />
        </svg>
      );

    case "evaluated":
      return (
        <svg {...COMMON_SVG_PROPS}>
          <circle cx="12" cy="12" r="8.5" />
          <path d="m8.5 12 2.3 2.3 4.8-5" />
        </svg>
      );

    case "insufficient":
      return (
        <svg {...COMMON_SVG_PROPS}>
          <circle cx="12" cy="12" r="8.5" />
          <path d="M12 8v4" />
          <circle cx="12" cy="16" r=".7" fill="currentColor" stroke="none" />
        </svg>
      );

    case "failed":
      return (
        <svg {...COMMON_SVG_PROPS}>
          <circle cx="12" cy="12" r="8.5" />
          <path d="m9 9 6 6" />
          <path d="m15 9-6 6" />
        </svg>
      );

    case "score":
      return (
        <svg {...COMMON_SVG_PROPS}>
          <path d="m12 3 2.6 5.3 5.9.9-4.3 4.2 1 5.9-5.2-2.8-5.2 2.8 1-5.9-4.3-4.2 5.9-.9L12 3z" />
        </svg>
      );

    case "history":
      return (
        <svg {...COMMON_SVG_PROPS}>
          <circle cx="12" cy="12" r="8.5" />
          <path d="M12 7v5l3 2" />
          <path d="M4.5 8.5 3.5 5.5" />
          <path d="M3.5 5.5h3" />
        </svg>
      );
      case "settings":
      return (
        <svg {...COMMON_SVG_PROPS}>
          <circle cx="12" cy="12" r="3" />
          <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1.01 1.51V21a2 2 0 1 1-4 0v-.09a1.65 1.65 0 0 0-1.01-1.51 1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06A1.65 1.65 0 0 0 4.7 15.08a1.65 1.65 0 0 0-1.51-1.01H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9.06a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33h.01A1.65 1.65 0 0 0 9.94 3.23V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1.01 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82v.01a1.65 1.65 0 0 0 1.51 1.01H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1.01z" />
        </svg>
      );

    default:

      return null;
  }
};

export default function Panel({ onNewCall, onHistory, onSettings }) {
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    const controller = new AbortController();

    const loadStats = async () => {
      setLoading(true);
      setError("");

      try {
        const response = await apiFetch(`${API_URL}/api/calls/stats`, {
          signal: controller.signal,
          headers: {
            Authorization: `Bearer ${getToken()}`,
          },
        });

        if (!response.ok) {
          throw new Error("No se pudieron cargar las estadísticas.");
        }

        const data = await response.json();
        setStats(data);
      } catch (err) {
        if (err.name !== "AbortError") {
          console.error("Error al cargar estadísticas:", err);
          setError(err?.message || "No se pudieron cargar las estadísticas.");
        }
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    };

    void loadStats();

    return () => controller.abort();
  }, []);

  return (
    <section className="dashboard">

      <div className="dashboard-header">
        <div>
          <span className="dashboard-eyebrow">
            RESUMEN GENERAL
          </span>

          <h1>Panel</h1>

          <p>
            Consulta el estado general de tus llamadas y
            accede rápidamente a las acciones principales.
          </p>
        </div>

        <button
          type="button"
          className="btn-primary dashboard-new-call"
          onClick={onNewCall}
        >
          + Nueva llamada
        </button>
      </div>

      {loading && (
        <div className="dashboard-state">
          <p>Cargando estadísticas...</p>
        </div>
      )}

      {!loading && error && (
        <div className="dashboard-state dashboard-error">
          <p>{error}</p>
        </div>
      )}

      {!loading && !error && stats && (
        <>
          <div className="dashboard-stats">

            <article className="dashboard-stat-card">
              <div className="dashboard-stat-icon">
                <DashboardIcon name="calls" />
              </div>

              <div>
                <span>Total de llamadas</span>
                <strong>{stats.total}</strong>
              </div>
            </article>

            <article className="dashboard-stat-card">
              <div className="dashboard-stat-icon">
                <DashboardIcon name="evaluated" />
              </div>

              <div>
                <span>Evaluadas</span>
                <strong>{stats.evaluated}</strong>
              </div>
            </article>

            <article className="dashboard-stat-card">
              <div className="dashboard-stat-icon">
                <DashboardIcon name="insufficient" />
              </div>

              <div>
                <span>No evaluables</span>
                <strong>{stats.insufficient}</strong>
              </div>
            </article>

            <article className="dashboard-stat-card">
              <div className="dashboard-stat-icon">
                <DashboardIcon name="failed" />
              </div>

              <div>
                <span>Fallidas</span>
                <strong>{stats.failed}</strong>
              </div>
            </article>

            <article className="dashboard-stat-card dashboard-score-card">
              <div className="dashboard-stat-icon">
                <DashboardIcon name="score" />
              </div>

              <div>
                <span>Score promedio</span>

                <strong>
                  {stats.average_score !== null
                    ? `${stats.average_score}/15`
                    : "—"}
                </strong>
              </div>
            </article>

          </div>

          <div className="dashboard-lower-grid">

            <section className="dashboard-panel-card">
              <div className="dashboard-card-header">
                <div>
                  <span className="dashboard-eyebrow">
                    ACTIVIDAD
                  </span>

                  <h2>Resumen de llamadas</h2>

                  <p>
                    Consulta el comportamiento general de
                    tus llamadas procesadas.
                  </p>
                </div>
              </div>

              <div className="dashboard-summary-list">

                <div className="dashboard-summary-row">
                  <span>Total registradas</span>
                  <strong>{stats.total}</strong>
                </div>

                <div className="dashboard-summary-row">
                  <span>Evaluadas correctamente</span>
                  <strong>{stats.evaluated}</strong>
                </div>

                <div className="dashboard-summary-row">
                  <span>Información insuficiente</span>
                  <strong>{stats.insufficient}</strong>
                </div>

                <div className="dashboard-summary-row">
                  <span>Análisis fallidos</span>
                  <strong>{stats.failed}</strong>
                </div>

              </div>
            </section>

            <section className="dashboard-panel-card">
              <div className="dashboard-card-header">
                <div>
                  <span className="dashboard-eyebrow">
                    ACCIONES RÁPIDAS
                  </span>

                  <h2>¿Qué deseas hacer?</h2>
                </div>
              </div>

              <div className="dashboard-actions">


                <button
                  type="button"
                  onClick={onHistory}
                  className="dashboard-action"
                >
                  <span className="dashboard-action-icon">
                    <DashboardIcon name="history" />
                  </span>

                  <div>
                    <strong>Ver historial</strong>
                    <small>
                      Revisar llamadas y resultados anteriores.
                    </small>
                  </div>
                </button>

                <button
                  type="button"
                  onClick={onSettings}
                  className="dashboard-action"
                >
                  <span className="dashboard-action-icon">
                    <DashboardIcon name="settings" />
                  </span>

                  <div>
                    <strong>Configuración</strong>
                    <small>
                      Ajustar preferencias de ProspectIA.
                    </small>
                  </div>
                </button>

              </div>
            </section>

          </div>
        </>
      )}

    </section>
  );
}
