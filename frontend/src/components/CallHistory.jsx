import { useEffect, useState } from "react";
import { API_URL } from "../config/api";
import { apiFetch, getToken } from "../utils/auth";
import { validateSearchText } from "../utils/validation";

const DATE_FORMATTER = new Intl.DateTimeFormat("es-MX", {
  day: "2-digit",
  month: "short",
  year: "numeric",
  hour: "2-digit",
  minute: "2-digit",
});

const formatDate = (value) => {
  if (!value) return "Fecha no disponible";

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) {
    return "Fecha no disponible";
  }

  return DATE_FORMATTER.format(date);
};

const getDiagnosisClass = (diagnosis = "") => {
  const normalized = String(diagnosis || "").toLowerCase();

  if (normalized.includes("cliente ideal")) {
    return "ideal";
  }

  if (normalized.includes("potencial")) {
    return "potential";
  }

  if (normalized.includes("no es fit")) {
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

const PAGE_SIZE = 10;

export default function CallHistory({ onSelectCall }) {
  const [calls, setCalls] = useState([]);
  const [totalCalls, setTotalCalls] = useState(0);
  const [search, setSearch] = useState("");
  // El cuadro de texto usa `search` directo (para que escribir se sienta
  // instantáneo); la búsqueda real al backend usa esta versión con
  // espera — sin esto, cada letra tecleada dispara su propia consulta
  // completa (dos queries: COUNT + SELECT) contra toda la tabla.
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [filter, setFilter] = useState("all");
  const [page, setPage] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const totalPages = Math.max(1, Math.ceil(totalCalls / PAGE_SIZE));
  const firstVisibleCall =
    totalCalls === 0 ? 0 : page * PAGE_SIZE + 1;
  const lastVisibleCall = Math.min(
    (page + 1) * PAGE_SIZE,
    totalCalls
  );

  useEffect(() => {
    const timer = setTimeout(() => {
      setDebouncedSearch(search);
    }, 300);

    return () => clearTimeout(timer);
  }, [search]);

  useEffect(() => {
    const isMountedRef = { current: true };
    const controller = new AbortController();

    const loadHistory = async () => {
      setLoading(true);
      setError("");

      try {
        const searchValidation = validateSearchText(debouncedSearch);

        if (searchValidation.error) {
          throw new Error(searchValidation.error);
        }

        const numericId =
          searchValidation.value &&
          /^\d+$/.test(searchValidation.value)
            ? Number(searchValidation.value)
            : null;

        /*
         * Si la búsqueda es únicamente numérica,
         * buscar directamente la llamada por ID.
         */
        if (numericId) {
          const responseById = await apiFetch(
            `${API_URL}/api/calls/${numericId}`,
            {
              signal: controller.signal,
              headers: {
                Authorization: `Bearer ${getToken()}`,
              },
            }
          );

          if (!responseById.ok) {
            if (isMountedRef.current) {
              setCalls([]);
              setTotalCalls(0);
            }

            return;
          }

          const callById = await responseById.json();

          if (isMountedRef.current) {
            setCalls(callById ? [callById] : []);
            setTotalCalls(callById ? 1 : 0);
          }

          return;
        }

        const params = new URLSearchParams({
          limit: String(PAGE_SIZE),
          offset: String(page * PAGE_SIZE),
          filter,
        });

        if (searchValidation.value) {
          params.set("search", searchValidation.value);
        }

        const response = await apiFetch(
          `${API_URL}/api/calls?${params}`,
          {
            signal: controller.signal,
            headers: {
              Authorization: `Bearer ${getToken()}`,
            },
          }
        );

        if (!response.ok) {
          throw new Error("No se pudo obtener el historial.");
        }

        const data = await response.json();

        if (isMountedRef.current) {
          setCalls(
            Array.isArray(data?.items) ? data.items : []
          );
          setTotalCalls(Number(data?.total) || 0);
        }
      } catch (err) {
        if (
          isMountedRef.current &&
          err.name !== "AbortError"
        ) {
          setError(
            err?.message ||
              "No se pudo cargar el historial de llamadas."
          );
        }
      } finally {
        if (isMountedRef.current) {
          setLoading(false);
        }
      }
    };

    loadHistory();

    return () => {
      isMountedRef.current = false;
      controller.abort();
    };
  }, [debouncedSearch, filter, page]);

  const goToPage = (nextPage) => {
    setPage(
      Math.min(
        Math.max(nextPage, 0),
        totalPages - 1
      )
    );
  };

  const handleSearchChange = (event) => {
    setSearch(event.target.value);
    setPage(0);
  };

  const handleFilterChange = (nextFilter) => {
    setFilter(nextFilter);
    setPage(0);
  };

  return (
    <section className="content-card history-card">
      <div className="history-header">
        <div>
          <span className="analysis-summary-label">
            Registro de llamadas
          </span>

          <p>
            Consulta las llamadas procesadas y revisa sus resultados.
          </p>
        </div>

        <div className="history-counter">
          <strong>{totalCalls}</strong>
          <span>llamadas</span>
        </div>
      </div>

      <div className="history-toolbar">
        <div className="history-search">
          <span aria-hidden="true">⌕</span>

          <input
            type="search"
            value={search}
            onChange={handleSearchChange}
            placeholder="Buscar prospecto, teléfono o setter..."
            aria-label="Buscar en historial"
            maxLength={100}
          />
        </div>

        <div
          className="history-filters"
          role="group"
          aria-label="Filtrar historial"
        >
          <button
            type="button"
            className={filter === "all" ? "active" : ""}
            onClick={() => handleFilterChange("all")}
          >
            Todas
          </button>

          <button
            type="button"
            className={filter === "evaluated" ? "active" : ""}
            onClick={() => handleFilterChange("evaluated")}
          >
            Evaluadas
          </button>

          <button
            type="button"
            className={
              filter === "insufficient" ? "active" : ""
            }
            onClick={() =>
              handleFilterChange("insufficient")
            }
          >
            No evaluables
          </button>

          <button
            type="button"
            className={filter === "failed" ? "active" : ""}
            onClick={() => handleFilterChange("failed")}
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

      {!loading && !error && calls.length === 0 && (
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

      {!loading && !error && calls.length > 0 && (
        <>
          <div className="history-list">
            {calls.map((call) => {
              const diagnosisClass = getDiagnosisClass(
                call.diagnosis
              );

              return (
                <button
                  type="button"
                  className="history-item"
                  key={call.id}
                  onClick={() =>
                    onSelectCall?.(call.id)
                  }
                >
                  <div className="history-item-main">
                    <div className="history-item-avatar">
                      {(call.prospect_name || "?")
                        .charAt(0)
                        .toUpperCase()}
                    </div>

                    <div className="history-item-info">
                      <div className="history-item-name-row">
                        <h3>
                          {call.prospect_name ||
                            "Sin nombre"}
                        </h3>

                        <span
                          className={`history-status-dot ${diagnosisClass}`}
                          aria-hidden="true"
                        />
                      </div>

                      <p>
                        {call.setter ||
                          "Setter no registrado"}

                        <span> · </span>

                        {formatDate(
                          call.call_datetime
                        )}
                      </p>

                      {call.phone && (
                        <span className="history-item-phone">
                          {call.phone}
                        </span>
                      )}
                    </div>
                  </div>

                  <div className="history-item-result">
                    {call.score !== null &&
                    call.score !== undefined ? (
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
                      {call.diagnosis ||
                        "Sin diagnóstico"}
                    </span>
                  </div>

                  <span
                    className="history-arrow"
                    aria-hidden="true"
                  >
                    →
                  </span>
                </button>
              );
            })}
          </div>

          <nav
            className="history-pagination"
            aria-label="Paginación del historial"
          >
            <span className="history-pagination-summary">
              Mostrando {firstVisibleCall}–{lastVisibleCall} de{" "}
              {totalCalls}
            </span>

            <div className="history-pagination-controls">
              <button
                type="button"
                className="btn-secondary history-pagination-button"
                onClick={() => goToPage(page - 1)}
                disabled={page === 0 || loading}
                aria-label="Página anterior"
              >
                Anterior
              </button>

              <span aria-live="polite">
                Página {page + 1} de {totalPages}
              </span>

              <button
                type="button"
                className="btn-secondary history-pagination-button"
                onClick={() => goToPage(page + 1)}
                disabled={
                  page >= totalPages - 1 || loading
                }
                aria-label="Página siguiente"
              >
                Siguiente
              </button>
            </div>
          </nav>
        </>
      )}
    </section>
  );
}