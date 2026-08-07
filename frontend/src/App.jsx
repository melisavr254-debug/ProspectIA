import { useState } from "react";
import Sidebar from "./components/Sidebar";
import WorkflowPanel from "./components/WorkflowPanel";
import CallRegister from "./components/CallRegister";
import AudioRecorder from "./components/AudioRecorder";
import { mapQuestion } from "./utils/questionMap";
import { API_URL } from "./config/api";
import "./App.css";

const STEP_LABELS = {
  register: "Registro",
  record: "Grabación",
  process: "Procesamiento",
  summary: "Resumen",
};

const STEP_NUMBERS = {
  register: 1,
  record: 2,
  process: 3,
  summary: 4,
};

function App() {
  const [currentCall, setCurrentCall] = useState(null);
  const [analysisResult, setAnalysisResult] = useState(null);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [copyStatus, setCopyStatus] = useState("");
  const [showCRMDetails, setShowCRMDetails] = useState(false);
  const [currentStep, setCurrentStep] = useState("register");
  const [activeView, setActiveView] = useState("panel");
  const stepNumber = STEP_NUMBERS[currentStep];

  const handleNewCall = () => {
    setCurrentCall(null);
    setAnalysisResult(null);
    setCurrentStep("register");
    setActiveView("new-call");
  };

  const handleToggleSidebar = () => {
    setSidebarCollapsed((prev) => !prev);
  };

  const handleCopySummary = async () => {
    const summaryText = analysisResult?.summary?.crm_summary;
    if (!summaryText) {
      return;
    }

    try {
      await navigator.clipboard.writeText(summaryText);
      setCopyStatus("Resumen copiado al portapapeles.");
    } catch {
      setCopyStatus("No se pudo copiar el resumen.");
    }

    window.setTimeout(() => {
      setCopyStatus("");
    }, 2500);
  };

  const createSafeFilename = (value) => {
    return (value || "prospecto")
      .trim()
      .replace(/\s+/g, "_")
      .replace(/[^a-zA-Z0-9_-]/g, "")
      .substring(0, 60);
  };

  const handleDownloadTranscription = async () => {
    const transcriptionUrl = analysisResult?.transcription_download_url;
    if (!transcriptionUrl) {
      return;
    }

    try {
      const response = await fetch(`${API_URL}${transcriptionUrl}`);
      if (!response.ok) {
        throw new Error("No se pudo descargar la transcripción.");
      }

      const text = await response.text();
      const blob = new Blob([text], { type: "text/plain;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      const callDateSource =
        currentCall?.call_datetime || currentCall?.created_at || currentCall?.createdAt;
      const downloadDate = (() => {
        const parsed = callDateSource ? new Date(callDateSource) : new Date();
        if (Number.isNaN(parsed.getTime())) {
          return new Date().toISOString().slice(0, 10);
        }
        return parsed.toISOString().slice(0, 10);
      })();
      const fileName = createSafeFilename(currentCall?.prospect_name);
      link.href = url;
      link.download = `${fileName}_${downloadDate}.txt`;
      link.click();
      URL.revokeObjectURL(url);

      setCopyStatus("Transcripción descargada.");
    } catch {
      setCopyStatus("No se pudo descargar la transcripción.");
    }

    window.setTimeout(() => {
      setCopyStatus("");
    }, 2500);
  };

  const handleCallCreated = (call) => {
    setCurrentCall(call);
    setAnalysisResult(null);
    setCurrentStep("record");
  };

  const pageContent = {
    panel: {
      title: "Panel",
      description: "Consulta el estado general de tus llamadas y accede rápido a las acciones principales.",
    },
    "new-call": {
      title: "Nueva llamada",
      description: "Registra los datos iniciales para comenzar la grabación y análisis.",
    },
    history: {
      title: "Historial",
      description: "Revisa las llamadas anteriores y los resultados generados por la IA.",
    },
    settings: {
      title: "Configuración",
      description: "Ajusta los proveedores y preferencias del flujo de ProspectIA.",
    },
  }[activeView];

  const handleProcessingStarted = () => {
    setCurrentStep("process");
  };

  const handleAnalysisReady = (result) => {
    setAnalysisResult(result);
    setCurrentStep("summary");
  };

  const handleFinishCall = () => {
    setCurrentCall(null);
    setAnalysisResult(null);
    setCurrentStep("register");
    setActiveView("panel");
  };

  const aiJson = analysisResult?.summary?.ai_json ?? {};
  const diagnosisInfo = aiJson.diagnostico_prospecto ?? {};
  const classificationLabel =
    (diagnosisInfo.clasificacion || diagnosisInfo.clasificacion_prospecto || diagnosisInfo.clasificacion_analisis || aiJson.clasificacion || aiJson.clasificacion_prospecto || aiJson.clasificacion_analisis || "")
      .toString()
      .trim();
  const isEvaluable =
    diagnosisInfo.llamada_evaluable === true ||
    ["true", "True", "TRUE", "yes", "Yes", "YES", "si", "sí", "Si", "SÍ"].includes(
      String(diagnosisInfo.llamada_evaluable).trim()
    ) ||
    typeof diagnosisInfo.puntuacion_total === "number" ||
    Array.isArray(aiJson.puntuacion_por_filtro) && aiJson.puntuacion_por_filtro.length > 0 ||
    Array.isArray(aiJson.green_flags) && aiJson.green_flags.length > 0 ||
    Array.isArray(aiJson.red_flags) && aiJson.red_flags.length > 0 ||
    Array.isArray(aiJson.preguntas_no_realizadas) && aiJson.preguntas_no_realizadas.length > 0;

  const scoreTotal =
    typeof diagnosisInfo.puntuacion_total === "number"
      ? diagnosisInfo.puntuacion_total
      : analysisResult?.summary?.score ?? 0;
  const diagnosisText =
    diagnosisInfo.diagnostico || analysisResult?.summary?.diagnosis || "";
  const diagnosisLabel =
    classificationLabel ||
    (!isEvaluable
      ? "Información insuficiente"
      : scoreTotal >= 12
      ? "Cliente ideal"
      : scoreTotal >= 9
      ? "Potencial"
      : "No es fit");
  const diagnosisCaption =
    diagnosisText ||
    (!classificationLabel && !isEvaluable ? "Llamada no evaluable" : "");

  const summaryGeneralText =
    aiJson.resumen_general?.trim() || aiJson.resumen_ejecutivo?.trim() || "";
  const crmSummaryText =
    analysisResult?.summary?.crm_summary?.trim() ||
    aiJson.resumen_para_crm?.trim() || "";
  const nextActionText =
    aiJson.proxima_accion?.trim() || aiJson.proxima_accion_sugerida?.trim() || "";
  const executiveSummaryText =
    summaryGeneralText || crmSummaryText || "";

  const filterList = Array.isArray(aiJson.puntuacion_por_filtro)
    ? aiJson.puntuacion_por_filtro
    : [];
  const filterCards = filterList.map((item) => {
    const label =
      item.filtro || item.label || item.nombre || item.name || "Filtro";
    const score =
      typeof item.puntuacion === "number"
        ? item.puntuacion
        : typeof item.score === "number"
        ? item.score
        : typeof item.valor === "number"
        ? item.valor
        : 0;
    const max =
      typeof item.max_puntuacion === "number"
        ? item.max_puntuacion
        : typeof item.total === "number"
        ? item.total
        : typeof item.puntaje_total === "number"
        ? item.puntaje_total
        : 5;
    const percent = max > 0 ? Math.round((score / max) * 100) : 0;
    return { label, score, max, percent };
  });

  const greenFlags = Array.isArray(aiJson.green_flags)
    ? aiJson.green_flags
    : [];
  const redFlags = Array.isArray(aiJson.red_flags) ? aiJson.red_flags : [];
  const pendingFlags = Array.isArray(aiJson.preguntas_no_realizadas)
    ? aiJson.preguntas_no_realizadas
    : [];

  const setterRating = aiJson.calificacion_setter ?? {};
  const coveragePercent =
    typeof setterRating.porcentaje_cobertura === "number"
      ? setterRating.porcentaje_cobertura
      : typeof setterRating.coverage === "number"
      ? setterRating.coverage
      : null;
  const questionsDone =
    typeof setterRating.preguntas_realizadas === "number"
      ? setterRating.preguntas_realizadas
      : null;
  const questionsPartial =
    typeof setterRating.preguntas_abordadas_parcialmente === "number"
      ? setterRating.preguntas_abordadas_parcialmente
      : null;
  const coverageMeta = coveragePercent !== null
    ? `${coveragePercent}%${questionsDone !== null ? ` · ${questionsDone} pregunt${questionsDone === 1 ? "a" : "as"} realizadas` : ""}${questionsPartial ? ` · ${questionsPartial} parcialmente` : ""}`
    : null;

  const isAnalysisFailed = analysisResult?.summary?.status === "analysis_failed";
  const shouldShowDetailedResults =
    !isAnalysisFailed &&
    (isEvaluable || filterCards.length > 0 || greenFlags.length > 0 || redFlags.length > 0 || pendingFlags.length > 0);
  const motivoNoEvaluable = diagnosisInfo.motivo_no_evaluable?.trim();

  const summaryLabelText = summaryGeneralText
    ? "Resumen ejecutivo"
    : crmSummaryText
    ? "Resumen para CRM"
    : "Resumen";

  return (
    <div className={`app-shell ${sidebarCollapsed ? "collapsed" : ""}`}>
      <Sidebar
        isOpen={sidebarOpen}
        collapsed={sidebarCollapsed}
        activeView={activeView}
        onNavigate={(view) => {
          setActiveView(view);
          setSidebarOpen(false);
        }}
        onClose={() => setSidebarOpen(false)}
        onToggleCollapse={handleToggleSidebar}
      />

      <main className={`main-area ${sidebarCollapsed ? "sidebar-collapsed" : ""}`}>
        <button
          type="button"
          className="mobile-menu-btn"
          onClick={() => setSidebarOpen(true)}
        >
          ☰
        </button>

        <header className="topbar">
          <div className="page-title">
            <span className="breadcrumb">ProspectIA</span>

            <h1>{pageContent.title}</h1>

            <p>{pageContent.description}</p>

            {activeView === "new-call" && (
              <p className="mobile-step-indicator">
                Paso {stepNumber} de 4 <span aria-hidden="true">·</span>{" "}
                {STEP_LABELS[currentStep]}
              </p>
            )}
          </div>

          {activeView === "new-call" && analysisResult?.summary && (
            <div className="page-actions">
              <button type="button" className="btn-primary" onClick={handleNewCall}>
                + Nueva llamada
              </button>
            </div>
          )}
        </header>

        <section className={`page-grid ${activeView !== "new-call" ? "single-column" : ""}`}>
          <div className="main-column">
            {activeView === "panel" && (
              <section className="content-card page-empty-state">
                <div className="card-title-row">
                  <div>
                    <h2>Panel de operaciones</h2>
                    <p>Gestiona el flujo de tus llamadas desde una vista centralizada.</p>
                  </div>
                  <button type="button" className="btn-primary" onClick={handleNewCall}>
                    + Nueva llamada
                  </button>
                </div>

                <div className="page-empty-grid">
                  <div className="page-empty-card">
                    <span className="page-pill">Estado actual</span>
                    <h3>{currentCall ? "Llamada en progreso" : "Sin llamada activa"}</h3>
                    <p>
                      {currentCall
                        ? `Prospecto: ${currentCall.prospect_name}`
                        : "Crea una nueva llamada para comenzar el flujo."}
                    </p>
                  </div>

                  <div className="page-empty-card">
                    <span className="page-pill">Próximo paso</span>
                    <h3>{currentCall ? "Grabación y análisis" : "Registro inicial"}</h3>
                    <p>
                      {currentCall
                        ? "Continúa con la grabación y revisa el resumen generado por la IA."
                        : "Completa los datos del prospecto para iniciar la llamada."}
                    </p>
                  </div>
                </div>
              </section>
            )}

            {activeView === "history" && (
              <section className="content-card page-empty-state">
                <div className="card-title-row">
                  <div>
                    <h2>Historial</h2>
                    <p>Pronto aquí podrás revisar tus llamadas anteriores.</p>
                  </div>
                </div>
                <div className="page-empty-card">
                  <span className="page-pill">En desarrollo</span>
                  <h3>Vista de historial disponible pronto</h3>
                  <p>La navegación ya está lista y el contenido se integrará sin afectar el flujo actual.</p>
                </div>
              </section>
            )}

            {activeView === "settings" && (
              <section className="content-card page-empty-state">
                <div className="card-title-row">
                  <div>
                    <h2>Configuración</h2>
                    <p>Gestiona los ajustes del sistema desde este módulo.</p>
                  </div>
                </div>
                <div className="page-empty-card">
                  <span className="page-pill">En desarrollo</span>
                  <h3>Configuraciones próximas</h3>
                  <p>Esta vista se mantiene aislada para no afectar la lógica de llamadas ni la IA.</p>
                </div>
              </section>
            )}

            {activeView === "new-call" && !currentCall && (
              <CallRegister onCallCreated={handleCallCreated} />
            )}

            {activeView === "new-call" && currentCall && (
              <>
                <section className="content-card call-summary">
                  <div className="card-title-row">
                    <h2>Detalle de llamada</h2>
                  </div>

                  <div className="summary-grid">
                    <p>
                      <strong>ID:</strong> {currentCall.id}
                    </p>

                    <p>
                      <strong>Prospecto:</strong> {currentCall.prospect_name}
                    </p>

                    <p>
                      <strong>Teléfono:</strong> {currentCall.phone}
                    </p>

                    <p>
                      <strong>Empresa:</strong>{" "}
                      {currentCall.company || "N/A"}
                    </p>
                  </div>
                </section>

                <AudioRecorder
                  callId={currentCall.id}
                  prospectName={currentCall.prospect_name}
                  onProcessingStarted={handleProcessingStarted}
                  onAnalysisReady={handleAnalysisReady}
                />

                {analysisResult?.summary && (
                  <section className="content-card analysis-result">
                    <div className="card-title-row">
                      <div>
                        <h2>Resultado IA</h2>
                        <p>
                          {analysisResult.summary.status === "analysis_failed"
                            ? "El audio y la transcripción quedaron guardados, pero el análisis no pudo completarse."
                            : "Revisa el resumen antes de registrarlo en el CRM."}
                        </p>
                      </div>

                      <div className="analysis-actions">
                        <button
                          type="button"
                          className="icon-action-btn"
                          onClick={handleCopySummary}
                          disabled={!analysisResult?.summary?.crm_summary}
                          aria-label="Copiar resumen"
                          title="Copiar al CRM"
                        >
                          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
                            <path d="M9 9H7a2 2 0 0 0-2 2v8a2 2 0 0 0 2 2h8a2 2 0 0 0 2-2v-2" stroke="#0f172a" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round"/>
                            <rect x="9" y="3" width="11" height="11" rx="2" stroke="#0f172a" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round"/>
                          </svg>
                        </button>

                        <button
                          type="button"
                          className="icon-action-btn"
                          onClick={handleDownloadTranscription}
                          disabled={!analysisResult.transcription_download_url}
                          aria-label="Descargar transcripción"
                          title="Descargar transcripción"
                        >
                          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
                            <path d="M12 3v10" stroke="#0f172a" strokeWidth="1.6" strokeLinecap="round"/>
                            <path d="m8 9 4 4 4-4" stroke="#0f172a" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round"/>
                            <path d="M5 15v2a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-2" stroke="#0f172a" strokeWidth="1.6" strokeLinecap="round"/>
                          </svg>
                        </button>
                      </div>
                    </div>

                    {copyStatus && (
                      <p className="copy-feedback">{copyStatus}</p>
                    )}

                    {analysisResult.summary.status === "analysis_failed" ? (
                      <div className="summary-grid">
                        <p>
                          <strong>Estado:</strong> Pendiente de análisis
                        </p>
                        <p>
                          <strong>Mensaje:</strong> {analysisResult.summary.message}
                        </p>
                      </div>
                    ) : (
                      <div className="summary-dashboard">
                        <div className={`summary-overview ${!shouldShowDetailedResults ? "overview-wide" : ""}`}>
                          <div className={`status-card ${isEvaluable ? "status-true" : "status-false"}`}>
                            <div className="status-pill">{diagnosisLabel}</div>
                            <p className="status-copy">{diagnosisCaption}</p>
                            {!isEvaluable && motivoNoEvaluable && (
                              <p className="analysis-note">{motivoNoEvaluable}</p>
                            )}
                          </div>

                          {shouldShowDetailedResults && (
                            <div className="score-card">
                              <div className="score-large">{scoreTotal}</div>
                              <div className="score-label">Puntuación</div>
                              <div className="score-subtitle">de 15</div>
                            </div>
                          )}

                          {shouldShowDetailedResults && coveragePercent !== null && (
                            <div className="coverage-card">
                              <div className="coverage-large">{coveragePercent}%</div>
                              <div className="coverage-label">Cobertura del setter</div>
                              {coverageMeta && <div className="coverage-meta">{coverageMeta}</div>}
                            </div>
                          )}
                        </div>

                        {shouldShowDetailedResults && (
                          <div className="flags-grid">
                            {greenFlags.length > 0 && (
                              <div className="flag-card">
                                <div className="flag-card-header">✅ Green Flags</div>
                                <ul>
                                  {greenFlags.map((flag, idx) => (
                                    <li key={idx}>{flag}</li>
                                  ))}
                                </ul>
                              </div>
                            )}

                            {redFlags.length > 0 && (
                              <div className="flag-card">
                                <div className="flag-card-header">❌ Red Flags</div>
                                <ul>
                                  {redFlags.map((flag, idx) => (
                                    <li key={idx}>{flag}</li>
                                  ))}
                                </ul>
                              </div>
                            )}

                            {pendingFlags.length > 0 && (
                              <div className="flag-card">
                                <div className="flag-card-header">❓ Pendientes</div>
                                <ul>
                                  {pendingFlags.map((flag, idx) => (
                                    <li key={idx}>• {mapQuestion(flag)}</li>
                                  ))}
                                </ul>
                              </div>
                            )}
                          </div>
                        )}

                        {shouldShowDetailedResults && filterCards.length > 0 && (
                          <div className="filter-cards">
                            {filterCards.map((item, index) => (
                              <div className="filter-card" key={index}>
                                <div className="filter-card-label">{item.label}</div>
                                <div className="filter-card-line">
                                  <div className="filter-card-fill" style={{ width: `${item.percent}%` }} />
                                </div>
                                <div className="filter-card-score">
                                  {item.score} / {item.max}
                                </div>
                              </div>
                            ))}
                          </div>
                        )}

                        {executiveSummaryText && (
                          <div className="executive-summary-card">
                            <div className="executive-summary-card-header">
                              <label className="analysis-summary-label">{summaryLabelText}</label>
                            </div>
                            <div className="executive-summary-content">
                              {executiveSummaryText}
                            </div>
                          </div>
                        )}

                        {shouldShowDetailedResults && nextActionText && (
                          <div className="next-step-card">
                            <div className="next-step-label">Próximo paso</div>
                            <p>{nextActionText}</p>
                          </div>
                        )}

                        {crmSummaryText && (
                          <div className="crm-accordion-card">
                            <button
                              type="button"
                              className="crm-accordion-toggle"
                              onClick={() => setShowCRMDetails((prev) => !prev)}
                              aria-expanded={showCRMDetails}
                            >
                              {showCRMDetails ? "Ocultar resumen completo para CRM" : "Ver resumen completo para CRM"}
                            </button>
                            {showCRMDetails && (
                              <div className="crm-accordion-content">
                                <pre>{crmSummaryText}</pre>
                              </div>
                            )}
                          </div>
                        )}

                        <div className="finalize-action-row">
                          <button type="button" className="btn-secondary" onClick={handleFinishCall}>
                            Finalizar
                          </button>
                        </div>
                      </div>
                    )}
                  </section>
                )}
              </>
            )}
          </div>

          {activeView === "new-call" && (
            <aside className="side-column">
              <WorkflowPanel currentStep={currentStep} />
            </aside>
          )}
        </section>
      </main>
    </div>
  );
}

export default App;
