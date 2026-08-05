import { useState } from "react";
import Sidebar from "./components/Sidebar";
import WorkflowPanel from "./components/WorkflowPanel";
import CallRegister from "./components/CallRegister";
import AudioRecorder from "./components/AudioRecorder";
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
  const [currentStep, setCurrentStep] = useState("register");
  const stepNumber = STEP_NUMBERS[currentStep];

  const handleNewCall = () => {
    setCurrentCall(null);
    setAnalysisResult(null);
    setCurrentStep("register");
  };

  const handleToggleSidebar = () => {
    setSidebarCollapsed((prev) => !prev);
  };

  const handleCopySummary = async () => {
    const summaryText = analysisResult?.summary?.summary;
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

  const handleCallCreated = (call) => {
    setCurrentCall(call);
    setAnalysisResult(null);
    setCurrentStep("record");
  };

  const handleProcessingStarted = () => {
    setCurrentStep("process");
  };

  const handleAnalysisReady = (result) => {
    setAnalysisResult(result);
    setCurrentStep("summary");
  };

  return (
    <div className={`app-shell ${sidebarCollapsed ? "collapsed" : ""}`}>
      <Sidebar
        isOpen={sidebarOpen}
        collapsed={sidebarCollapsed}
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

            <h1>Nueva llamada</h1>

            <p>
            Registra los datos iniciales para comenzar la grabación y análisis.
            </p>

            <p className="mobile-step-indicator">
              Paso {stepNumber} de 4 <span aria-hidden="true">·</span>{" "}
              {STEP_LABELS[currentStep]}
            </p>
          </div>

          <div className="page-actions">
            <button type="button" className="btn-primary" onClick={handleNewCall}>
              + Nueva llamada
            </button>
          </div>
        </header>

        <section className="page-grid">
          <div className="main-column">
            {!currentCall ? (
              <CallRegister onCallCreated={handleCallCreated} />
            ) : (
              <>
                <section className="content-card call-summary">
                  <div className="card-title-row">
                    <h2>Detalle de llamada</h2>

                    <button
                      type="button"
                      className="btn-secondary"
                      onClick={handleNewCall}
                    >
                      Nueva llamada
                    </button>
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
                          disabled={!analysisResult.summary.summary}
                          aria-label="Copiar resumen"
                        >
                          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
                            <path d="M9 9H7a2 2 0 0 0-2 2v8a2 2 0 0 0 2 2h8a2 2 0 0 0 2-2v-2" stroke="#0f172a" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round"/>
                            <rect x="9" y="3" width="11" height="11" rx="2" stroke="#0f172a" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round"/>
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
                      <>
                        <div className="summary-grid">
                          <p>
                            <strong>Diagnóstico:</strong>{" "}
                            {analysisResult.summary.diagnosis}
                          </p>
                          <p>
                            <strong>Puntuación:</strong> {analysisResult.summary.score} / 15
                          </p>
                        </div>

                        <label className="analysis-summary-label" htmlFor="ai-summary">
                          Resumen para CRM
                        </label>
                        <textarea
                          id="ai-summary"
                          className="analysis-summary-text"
                          value={analysisResult.summary.summary}
                          readOnly
                        />
                      </>
                    )}
                  </section>
                )}
              </>
            )}
          </div>

          <aside className="side-column">
            <WorkflowPanel currentStep={currentStep} />
          </aside>
        </section>
      </main>
    </div>
  );
}

export default App;
