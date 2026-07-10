import { useState } from "react";
import Sidebar from "./components/Sidebar";
import WorkflowPanel from "./components/WorkflowPanel";
import CallRegister from "./components/CallRegister";
import AudioRecorder from "./components/AudioRecorder";
import "./App.css";

function App() {
  const [currentCall, setCurrentCall] = useState(null);

  const currentStep = currentCall ? "record" : "register";

  const handleNewCall = () => {
    setCurrentCall(null);
  };

  return (
    <div className="app-shell">
      <Sidebar />

      <main className="main-area">
        <header className="topbar">
          <div>
            <span className="breadcrumb">ProspectIA</span>
            <h1>Nueva llamada</h1>
            <p>
              Registra los datos iniciales para comenzar la grabación y análisis.
            </p>
          </div>

          <div className="user-chip">
            <span>SP</span>
            <div>
              <strong>Setter Profile</strong>
              <p>Sesión activa</p>
            </div>
          </div>
        </header>

        <section className="page-grid">
          <div className="main-column">
            {!currentCall ? (
              <CallRegister onCallCreated={setCurrentCall} />
            ) : (
              <>
                <section className="content-card call-summary">
                  <div className="card-title-row">
                    <h2>Llamada registrada</h2>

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
                      {currentCall.company || "Sin empresa"}
                    </p>
                  </div>
                </section>

                <AudioRecorder callId={currentCall.id} />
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