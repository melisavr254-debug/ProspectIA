import { useEffect, useReducer, useRef } from "react";
import Sidebar from "./components/Sidebar";
import WorkflowPanel from "./components/WorkflowPanel";
import CallRegister from "./components/CallRegister";
import AudioRecorder from "./components/AudioRecorder";
import CallHistory from "./components/CallHistory";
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

const PAGE_CONTENT = {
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
};

const FILTER_DEFINITIONS = ["Problema", "Preparación", "Personalidad"];

const createSafeFilename = (value) => (value || "prospecto")
  .trim()
  .replace(/\s+/g, "_")
  .replace(/[^a-zA-Z0-9_-]/g, "")
  .substring(0, 60);

const getItemText = (item) => {
  if (typeof item === "string") return item;
  return item?.codigo_pregunta || item?.pregunta || item?.descripcion || item?.justificacion || "";
};

const classificationClass = (classification) => {
  if (classification === "Green Flag") return "green";
  if (classification === "Red Flag") return "red";
  if (classification === "Información insuficiente") return "yellow";
  return "neutral";
};

const initialAppState = {
  currentCall: null,
  analysisResult: null,
  isHistoryView: false,
  sidebarOpen: false,
  sidebarCollapsed: false,
  copyStatus: "",
  showCRMDetails: false,
  expandedSections: {},
  currentStep: "register",
  activeView: "panel",
  isProcessing: false,
};

function appReducer(state, action) {
  if (action.type === "toggleSidebar") {
    return { ...state, sidebarCollapsed: !state.sidebarCollapsed };
  }
  if (action.type === "toggleSection") {
    return {
      ...state,
      expandedSections: {
        ...state.expandedSections,
        [action.section]: !state.expandedSections[action.section],
      },
    };
  }
  if (action.type === "toggleCRMDetails") {
    return { ...state, showCRMDetails: !state.showCRMDetails };
  }
  if (action.type === "historyCallSelected") {
    return {
      ...state,
      currentCall: action.call,
      analysisResult: action.result,
      isHistoryView: true,
      currentStep: "summary",
      activeView: "history",
      isProcessing: false,
      expandedSections: {},
      showCRMDetails: false,
    };
  }
  if (action.type === "resetCall") {
    return {
      ...state,
      currentCall: null,
      analysisResult: null,
      isHistoryView: false,
      currentStep: "register",
      activeView: action.view,
      isProcessing: false,
      expandedSections: {},
      showCRMDetails: false,
    };
  }
  if (action.type === "callCreated") {
    return {
      ...state,
      currentCall: action.call,
      analysisResult: null,
      isHistoryView: false,
      currentStep: "record",
      activeView: "new-call",
      isProcessing: false,
      expandedSections: {},
      showCRMDetails: false,
    };
  }
  if (action.type === "analysisReady") return { ...state, isProcessing: false, analysisResult: action.result, expandedSections: {}, showCRMDetails: false, currentStep: "summary" };
  if (action.type === "processingStarted") return { ...state, isProcessing: true, currentStep: "process" };
  return { ...state, [action.type]: action.value };
}

function App() {
  const [state, dispatch] = useReducer(appReducer, initialAppState);
  const {
    currentCall,
    analysisResult,
    isHistoryView,
    sidebarOpen,
    sidebarCollapsed,
    copyStatus,
    showCRMDetails,
    expandedSections,
    currentStep,
    activeView,
    isProcessing,
  } = state;
  const analysisResultRef = useRef(null);
  const stepNumber = STEP_NUMBERS[currentStep];

 const handleNewCall = () => {
  if (isProcessing && !isHistoryView) {
    return;
  }

  dispatch({ type: "resetCall", view: "new-call" });
};

  const handleToggleSidebar = () => {
    dispatch({ type: "toggleSidebar" });
  };

  const handleCopySummary = async () => {
    const crmSummaryBase = crmSummaryText
      .replace(/\n(?:PRÓXIMA ACCIÓN SUGERIDA|PRÓXIMA ACCIÓN)\s*[\s\S]*$/i, "")
      .trim();
    const summaryText = [
      crmSummaryBase,
      summaryGeneralText && `RESUMEN GENERAL\n${summaryGeneralText}`,
      nextActionText && `PRÓXIMA ACCIÓN SUGERIDA\n${nextActionText}`,
    ]
      .filter(Boolean)
      .join("\n\n");

    if (!summaryText) {
      return;
    }

    try {
      await navigator.clipboard.writeText(summaryText);
      dispatch({ type: "copyStatus", value: "Resumen copiado al portapapeles." });
    } catch {
      dispatch({ type: "copyStatus", value: "No se pudo copiar el resumen." });
    }

    window.setTimeout(() => {
      dispatch({ type: "copyStatus", value: "" });
    }, 2500);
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

      dispatch({ type: "copyStatus", value: "Transcripción descargada." });
    } catch {
      dispatch({ type: "copyStatus", value: "No se pudo descargar la transcripción." });
    }

    window.setTimeout(() => {
      dispatch({ type: "copyStatus", value: "" });
    }, 2500);
  };

  const handleCallCreated = (call) => {
    dispatch({ type: "callCreated", call });
  };

const handleSelectCall = async (callId) => {
  try {
    const response = await fetch(`${API_URL}/api/calls/${callId}`);

    if (!response.ok) {
      throw new Error("No se pudo cargar la llamada.");
    }

    const callDetail = await response.json();

    dispatch({
      type: "historyCallSelected",
      call: callDetail,
      result: {
        ...callDetail,
        summary: {
          status: callDetail.status,
          summary: callDetail.ai_summary || "",
          crm_summary: callDetail.crm_summary || "",
          score: callDetail.ai_score,
          diagnosis: callDetail.ai_diagnosis,
          ai_json: callDetail.ai_json,
        },
        transcription_download_url:
          `/api/calls/${callId}/transcription/download`,
      },
    });
  } catch (error) {
    console.error("Error al cargar la llamada:", error);
  }
};

  const pageContent = PAGE_CONTENT[activeView];

  const handleProcessingStarted = () => {
    dispatch({ type: "processingStarted" });
  };

  const handleAnalysisReady = (result) => {
    dispatch({ type: "analysisReady", result });
  };

  useEffect(() => {
    if (analysisResult?.summary && analysisResultRef.current) {
      analysisResultRef.current.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  }, [analysisResult]);

  const handleFinishCall = () => {
    dispatch({ type: "resetCall", view: "panel" });
  };

  const aiJson = analysisResult?.summary?.ai_json ?? {};
  const diagnosisInfo = aiJson.diagnostico_prospecto ?? {};
  const classificationLabel =
    (diagnosisInfo.clasificacion || diagnosisInfo.clasificacion_prospecto || diagnosisInfo.clasificacion_analisis || aiJson.clasificacion || aiJson.clasificacion_prospecto || aiJson.clasificacion_analisis || "")
      .toString()
      .trim();
  const isEvaluable =
    diagnosisInfo.llamada_evaluable === true ||
    ["true", "yes", "si", "sí"].includes(
      String(diagnosisInfo.llamada_evaluable).trim().toLowerCase()
    );

  const scoreTotal =
    typeof diagnosisInfo.puntuacion_total === "number"
      ? diagnosisInfo.puntuacion_total
      : analysisResult?.summary?.score ?? 0;
  const diagnosisText =
    diagnosisInfo.diagnostico || analysisResult?.summary?.diagnosis || "";
  const diagnosisLabel =
    diagnosisText ||
    classificationLabel ||
    (!isEvaluable
      ? "Información insuficiente"
      : scoreTotal >= 12
      ? "Cliente ideal"
      : scoreTotal >= 9
      ? "Potencial"
      : "No es fit");
  const summaryGeneralText =
    aiJson.resumen_general?.trim() || aiJson.resumen_ejecutivo?.trim() || "";
  const crmSummaryText =
    analysisResult?.summary?.crm_summary?.trim() ||
    aiJson.resumen_para_crm?.trim() || "";
  const nextActionText =
    aiJson.proxima_accion?.trim() || aiJson.proxima_accion_sugerida?.trim() || "";
  const executiveSummaryText =
    summaryGeneralText || crmSummaryText || "";

  const evaluatedQuestions = Array.isArray(aiJson.preguntas_evaluadas)
    ? aiJson.preguntas_evaluadas
    : [];
  const filterScores = FILTER_DEFINITIONS.map((filterName) => {
    const source = Array.isArray(aiJson.puntuacion_por_filtro)
      ? aiJson.puntuacion_por_filtro.find((item) => item?.filtro === filterName)
      : null;
    const questions = evaluatedQuestions.filter((item) => item?.filtro === filterName);
    const score = Number(source?.green_flags ?? questions.filter((item) => item?.clasificacion === "Green Flag").length) || 0;
    return { name: filterName, score: Math.min(score, 5), questions };
  });
  const greenFlags = Array.isArray(diagnosisInfo.green_flags) ? diagnosisInfo.green_flags : [];
  const redFlags = Array.isArray(diagnosisInfo.red_flags) ? diagnosisInfo.red_flags : [];
  const pendingQuestions = Array.isArray(diagnosisInfo.preguntas_no_realizadas)
    ? diagnosisInfo.preguntas_no_realizadas
    : [];
  const insufficientInfo = Array.isArray(diagnosisInfo.informacion_insuficiente)
    ? diagnosisInfo.informacion_insuficiente
    : [];

  const getQuestionByCode = (code) =>
  evaluatedQuestions.find(
    (question) => question?.codigo_pregunta === code
  ) || null;

  const toggleSection = (section) => {
    dispatch({ type: "toggleSection", section });
  };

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

  const motivoNoEvaluable = diagnosisInfo.motivo_no_evaluable?.trim() || "La transcripción no contiene información suficiente para evaluar al prospecto.";

  const summaryLabelText = summaryGeneralText
    ? "Resumen general"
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
          if (view === "new-call") {
            dispatch({ type: "resetCall", view: "new-call" });
          } else {
            dispatch({ type: "activeView", value: view });
          }
          dispatch({ type: "sidebarOpen", value: false });
        }}
        onClose={() => dispatch({ type: "sidebarOpen", value: false })}
        onToggleCollapse={handleToggleSidebar}
      />

      <main className={`main-area ${sidebarCollapsed ? "sidebar-collapsed" : ""}`}>
        <button
          type="button"
          className="mobile-menu-btn"
          onClick={() => dispatch({ type: "sidebarOpen", value: true })}
          aria-label="Abrir menú lateral"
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
              <button type="button" className="btn-primary" onClick={handleNewCall} disabled={isProcessing}>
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
              <CallHistory onSelectCall={handleSelectCall} />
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

{((activeView === "new-call" && currentCall && !isHistoryView) ||
  (activeView === "history" && currentCall && isHistoryView)) && (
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

                {isHistoryView ? (
                  currentCall.audio_filename && (
                  <section className="content-card recording-card">
                    <div className="preview-card">
                      <div className="preview-card-header compact-preview-header">
                        <div>
                          <h3>Audio Grabado</h3>
                        </div>
                      </div>

                      <audio
                        controls
                        src={`${API_URL}/api/calls/${currentCall.id}/audio/stream`}
                        aria-label="Audio grabado"
                      />
                    </div>
                  </section>
                  )
                ) : (
                  <AudioRecorder
                    callId={currentCall.id}
                    prospectName={currentCall.prospect_name}
                    onProcessingStarted={handleProcessingStarted}
                    onAnalysisReady={handleAnalysisReady}
                  />
                )}

                {analysisResult?.summary && (
                  <section className="content-card analysis-result" ref={analysisResultRef}>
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
                          disabled={!summaryGeneralText && !nextActionText && !crmSummaryText}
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
                        {!isEvaluable ? (
                            <div className="non-evaluable-result">
                              <div className="non-evaluable-icon" aria-hidden="true">
                                ⚠
                              </div>

                              <span className="non-evaluable-badge">
                                Llamada no evaluable
                              </span>

                              <h2>No fue posible evaluar al prospecto</h2>

                              <p className="non-evaluable-description">
                                La información disponible en la transcripción no es suficiente
                                para generar una evaluación confiable.
                              </p>

                              <div className="non-evaluable-reason">
                                <span>Motivo</span>
                                <p>{motivoNoEvaluable}</p>
                              </div>
                            </div>
                          ) : (
                          <>
                            <div className="summary-overview">
                              <div className="status-card status-true">
                                <div className="overview-label">Diagnóstico</div>
                                <div className="status-pill">{diagnosisLabel}</div>
                              </div>
                              <div className="score-card">
                                <div className="overview-label">Puntuación</div>
                                <div className="score-large">{scoreTotal} <small>/ 15</small></div>
                                <div className="score-label">Green Flags identificadas</div>
                              </div>
                              {coveragePercent !== null && (
                                <div className="coverage-card">
                                  <div className="overview-label">Cobertura</div>
                                  <div className="coverage-large">{coveragePercent}%</div>
                                  {coverageMeta && <div className="coverage-meta">{coverageMeta}</div>}
                                </div>
                              )}
                            </div>

                            <div className="analysis-interpretation">
                              {diagnosisInfo.interpretacion || "Revisa las señales identificadas antes de registrar la llamada en el CRM."}
                            </div>

                            <div className="filter-cards">
                              {filterScores.map(({ name, score, questions }) => {
                                const isExpanded = Boolean(expandedSections[`filter-${name}`]);
                                return (
                                  <div className={`filter-card ${isExpanded ? "expanded" : ""}`} key={name}>
                                    <button type="button" className="expandable-card-toggle" onClick={() => toggleSection(`filter-${name}`)} aria-expanded={isExpanded}>
                                      <span>{name}</span><strong>{score}/5</strong><span aria-hidden="true">{isExpanded ? "⌃" : "⌄"}</span>
                                    </button>
                                    <div className="filter-card-line"><div className="filter-card-fill" style={{ width: `${score * 20}%` }} /></div>
                                    {isExpanded && <div className="question-list">
                                      {questions.map((question) => (
                                        <article className="question-item" key={question.codigo_pregunta}>
                                          <div className="question-item-heading"><strong>{question.codigo_pregunta}</strong><span className={`classification-dot ${classificationClass(question.clasificacion)}`} />{question.clasificacion || "Sin clasificación"}</div>
                                          <p className="question-text">{question.pregunta}</p>
                                          {question.evidencia && <p><b>Evidencia:</b> {question.evidencia}</p>}
                                          {question.justificacion && <p><b>Justificación:</b> {question.justificacion}</p>}
                                        </article>
                                      ))}
                                      {!questions.length && <p className="empty-detail">No hay preguntas evaluadas para este filtro.</p>}
                                    </div>}
                                  </div>
                                );
                              })}
                            </div>

                            <ExpandableListCard
    title="Green Flags"
    subtitle="Señales positivas identificadas"
    items={greenFlags}
    icon="🟢"
    sectionKey="green-flags"
    expandedSections={expandedSections}
    toggleSection={toggleSection}
    getItemText={getItemText}
    getQuestionByCode={getQuestionByCode}
  />

{redFlags.length > 0 && (
  <ExpandableListCard
    title="Red Flags"
    subtitle="Riesgos identificados"
    items={redFlags}
    icon="🔴"
    sectionKey="red-flags"
    expandedSections={expandedSections}
    toggleSection={toggleSection}
    getItemText={getItemText}
    getQuestionByCode={getQuestionByCode}
  />
)}

{pendingQuestions.length > 0 && (
  <ExpandableListCard
    title="Preguntas no realizadas"
    subtitle="Aspectos que no se cubrieron durante la llamada"
    items={pendingQuestions}
    icon="🟡"
    sectionKey="pending"
    expandedSections={expandedSections}
    toggleSection={toggleSection}
    getItemText={getItemText}
    getQuestionByCode={getQuestionByCode}
  />
)}

{insufficientInfo.length > 0 && (
  <ExpandableListCard
    title="Información insuficiente"
    subtitle="Aspectos que requieren mayor exploración"
    items={insufficientInfo}
    icon="⚪"
    sectionKey="insufficient"
    expandedSections={expandedSections}
    toggleSection={toggleSection}
    getItemText={getItemText}
    getQuestionByCode={getQuestionByCode}
  />
)}

                        {executiveSummaryText && (
                          <div className="executive-summary-card">
                            <div className="executive-summary-card-header">
                              <span className="analysis-summary-label">{summaryLabelText}</span>
                            </div>
                            <div className="executive-summary-content">
                              {executiveSummaryText}
                            </div>
                          </div>
                        )}

                        {nextActionText && (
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
                              onClick={() => dispatch({ type: "toggleCRMDetails" })}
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
                          </>
                        )}
                      </div>
                    )}
                  </section>
                )}
              </>
            )}
          </div>

          {(activeView === "new-call" || (activeView === "history" && isHistoryView)) && (
            <aside className="side-column">
              <WorkflowPanel
                currentStep={currentStep}
                isHistoryView={isHistoryView}
              />
            </aside>
          )}
        </section>
      </main>
    </div>
  );
}

function ExpandableListCard({
  title,
  subtitle,
  items,
  icon,
  sectionKey,
  expandedSections,
  toggleSection,
  getItemText,
  getQuestionByCode,
}) {
  const expanded = Boolean(expandedSections[sectionKey]);

  return (
    <div
      className={`flag-card expandable-list-card ${
        expanded ? "expanded" : ""
      }`}
    >
      <button
        type="button"
        className="expandable-card-toggle"
        onClick={() => toggleSection(sectionKey)}
        aria-expanded={expanded}
      >
        <div className="expandable-card-main">
          <div className="expandable-card-title">
            <span className="expandable-card-icon">{icon}</span>

            <div>
              <strong>{title}</strong>
              <span className="expandable-card-count">
                {items.length}
              </span>
            </div>
          </div>

          <span
            className="expandable-card-chevron"
            aria-hidden="true"
          >
            {expanded ? "⌃" : "⌄"}
          </span>
        </div>

        <span className="expandable-card-subtitle">
          {subtitle}
        </span>
      </button>

      {expanded && (
        <div className="flag-detail-list">
          {items.length > 0 ? (
            items.map((item, index) => {
              const code =
                typeof item === "string"
                  ? item
                  : item?.codigo_pregunta;

              const question =
                getQuestionByCode?.(code) ||
                (typeof item === "object" ? item : null);

              return (
                <article
                  className="flag-detail-item"
                  key={`${sectionKey}-${code || index}`}
                >
                  <div className="flag-detail-header">
                    <span className="flag-detail-code">
                      {code || `Elemento ${index + 1}`}
                    </span>

                    {question?.clasificacion && (
                      <span
                        className={`flag-detail-classification ${classificationClass(
                          question.clasificacion
                        )}`}
                      >
                        {question.clasificacion}
                      </span>
                    )}
                  </div>

                  {question?.pregunta && (
                    <div className="flag-detail-question">
                      <span>Pregunta</span>
                      <p>{question.pregunta}</p>
                    </div>
                  )}

                  {question?.evidencia && (
                    <div className="flag-detail-evidence">
                      <span>Evidencia</span>
                      <p>{question.evidencia}</p>
                    </div>
                  )}

                  {question?.justificacion && (
                    <div className="flag-detail-justification">
                      <span>Justificación</span>
                      <p>{question.justificacion}</p>
                    </div>
                  )}

                  {!question?.pregunta &&
                    !question?.evidencia &&
                    !question?.justificacion && (
                      <p className="empty-detail">
                        {getItemText(item)}
                      </p>
                    )}
                </article>
              );
            })
          ) : (
            <p className="empty-detail">
              No se identificaron elementos en esta categoría.
            </p>
          )}
        </div>
      )}
    </div>
  );
}

export default App;
