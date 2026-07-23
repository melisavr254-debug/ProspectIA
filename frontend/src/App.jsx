import { useState } from "react";
import Sidebar from "./components/Sidebar";
import WorkflowPanel from "./components/WorkflowPanel";
import CallRegister from "./components/CallRegister";
import AudioRecorder from "./components/AudioRecorder";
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
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [currentStep, setCurrentStep] = useState("register");
  const stepNumber = STEP_NUMBERS[currentStep];

  const handleNewCall = () => {
    setCurrentCall(null);
    setCurrentStep("register");
  };

  const handleCallCreated = (call) => {
    setCurrentCall(call);
    setCurrentStep("record");
  };

  const handleProcessingStarted = () => {
    setCurrentStep("process");
  };

  return (
    <div className="app-shell">
      <Sidebar
        isOpen={sidebarOpen}
        onClose={() => setSidebarOpen(false)}
      />

      <main className="main-area">
        <button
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

                    <button className="btn-secondary" onClick={handleNewCall}>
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
                />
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
