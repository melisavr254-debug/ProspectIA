import { useEffect, useMemo, useState } from "react";
import { API_URL } from "../config/api";

const formatDate = (value) => {
  if (!value) return "Fecha no disponible";

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) {
    return "Fecha no disponible";
  }

  return new Intl.DateTimeFormat("es-MX", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  }).format(date);
};

const getDiagnosisClass = (diagnosis = "") => {
  const normalized = String(diagnosis || "").toLowerCase();

  if (
    normalized.includes("cliente ideal")
  ) {
    return "ideal";
  }

  if (normalized.includes("potencial")) {
    return "potential";
  }

  if (
    normalized.includes("no es fit")
  ) {
    return "not-fit";
  }

  if (
    normalized.includes("información insuficiente") ||
    normalized.includes("informacion insuficiente")
  ) {
    return "insufficient";
  }

  if (normalized.includes("dudoso")) {
    return "doubtful";
  }

  return "neutral";
};

export default function CallHistory({ onSelectCall }) {
  const [calls, setCalls] = useState([]);
  const [search, setSearch] = useState("");
  const [filter, setFilter] = useState("all");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;

    const loadHistory = async () => {
      setLoading(true);
      setError("");

      try {
        const response = await fetch(`${API_URL}/api/calls`);

        if (!response.ok) {
          throw new Error("No se pudo obtener el historial.");
        }

        const data = await response.json();

        if (!cancelled) {
          setCalls(Array.isArray(data) ? data : []);
        }
      } catch (err) {
        if (!cancelled) {
          setError(
            err?.message || "No se pudo cargar el historial de llamadas."
          );
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    };

    loadHistory();

    return () => {
      cancelled = true;
    };
  }, []);

  const filteredCalls = useMemo(() => {
    const query = search.trim().toLowerCase();

    return calls.filter((call) => {
      const matchesSearch =
        !query ||
        [
          call.prospect_name,
          call.phone,
          call.company,
          call.setter,
          call.diagnosis,
        ]
          .filter(Boolean)
          .some((value) => String(value).toLowerCase().includes(query));

      const diagnosis = String(call.diagnosis || "").toLowerCase();

      let matchesFilter = true;

      if (filter === "evaluated") {
        matchesFilter =
          call.status === "analyzed" &&
          !diagnosis.includes("información insuficiente") &&
          !diagnosis.includes("informacion insuficiente");
      }

      if (filter === "insufficient") {
        matchesFilter =
          diagnosis.includes("información insuficiente") ||
          diagnosis.includes("informacion insuficiente");
      }

      if (filter === "failed") {
        matchesFilter = call.status === "analysis_failed";
      }

      return matchesSearch && matchesFilter;
    });
  }, [calls, search, filter]);

  return (
    <section className="content-card history-card">
      <div className="history-header">
        <div>
          <span className="analysis-summary-label">Registro de llamadas</span>
          <h2>Historial</h2>
          <p>
            Consulta las llamadas procesadas y revisa nuevamente sus resultados.
          </p>
        </div>

        <div className="history-counter">
          <strong>{calls.length}</strong>
          <span>llamadas</span>
        </div>
      </div>

      <div className="history-toolbar">
        <div className="history-search">
          <span aria-hidden="true">⌕</span>

          <input
            type="search"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder="Buscar prospecto, teléfono o setter..."
            aria-label="Buscar en historial"
          />
        </div>

        <div className="history-filters" role="group" aria-label="Filtrar historial">
          <button
            type="button"
            className={filter === "all" ? "active" : ""}
            onClick={() => setFilter("all")}
          >
            Todas
          </button>

          <button
            type="button"
            className={filter === "evaluated" ? "active" : ""}
            onClick={() => setFilter("evaluated")}
          >
            Evaluadas
          </button>

          <button
            type="button"
            className={filter === "insufficient" ? "active" : ""}
            onClick={() => setFilter("insufficient")}
          >
            No evaluables
          </button>

          <button
            type="button"
            className={filter === "failed" ? "active" : ""}
            onClick={() => setFilter("failed")}
          >
            Fallidas
          </button>
        </div>
      </div>

      {loading && (
        <div className="history-state">
          <div className="history-loading-dot" />
          <p>Cargando historial...</p>
        </div>
      )}

      {!loading && error && (
        <div className="history-state history-error">
          <span>⚠</span>
          <p>{error}</p>

          <button
            type="button"
            className="btn-secondary"
            onClick={() => window.location.reload()}
          >
            Reintentar
          </button>
        </div>
      )}

      {!loading && !error && filteredCalls.length === 0 && (
        <div className="history-state">
          <span className="history-empty-icon">◌</span>
          <h3>No hay llamadas para mostrar</h3>
          <p>
            {search || filter !== "all"
              ? "Prueba con otro criterio de búsqueda o filtro."
              : "Las llamadas procesadas aparecerán aquí."}
          </p>
        </div>
      )}

      {!loading && !error && filteredCalls.length > 0 && (
        <div className="history-list">
          {filteredCalls.map((call) => {
            const diagnosisClass = getDiagnosisClass(call.diagnosis);

            return (
              <button
                type="button"
                className="history-item"
                key={call.id}
                onClick={() => onSelectCall?.(call.id)}
              >
                <div className="history-item-main">
                  <div className="history-item-avatar">
                    {(call.prospect_name || "?").charAt(0).toUpperCase()}
                  </div>

                  <div className="history-item-info">
                    <div className="history-item-name-row">
                      <h3>{call.prospect_name || "Sin nombre"}</h3>

                      <span
                        className={`history-status-dot ${diagnosisClass}`}
                        aria-hidden="true"
                      />
                    </div>

                    <p>
                      {call.setter || "Setter no registrado"}
                      <span> · </span>
                      {formatDate(call.call_datetime)}
                    </p>

                    {call.phone && (
                      <span className="history-item-phone">
                        {call.phone}
                      </span>
                    )}
                  </div>
                </div>

                <div className="history-item-result">
                  {call.score !== null && call.score !== undefined ? (
                    <div className="history-score">
                      <strong>{call.score}</strong>
                      <span>/15</span>
                    </div>
                  ) : (
                    <div className="history-score history-score-empty">
                      <span>—</span>
                    </div>
                  )}

                  <span
                    className={`history-diagnosis ${diagnosisClass}`}
                  >
                    {call.diagnosis || "Sin diagnóstico"}
                  </span>
                </div>

                <span className="history-arrow" aria-hidden="true">
                  →
                </span>
              </button>
            );
          })}
        </div>
      )}
    </section>
  );
}
