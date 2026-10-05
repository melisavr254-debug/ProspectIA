import { useEffect, useReducer, useRef, useState } from "react";
import {useLocation,useNavigate,useParams,} from "react-router-dom";
import Sidebar from "./components/Sidebar";
import Panel from "./components/Panel";
import WorkflowPanel from "./components/WorkflowPanel";
import CallQuickForm from "./components/CallQuickForm";
import AudioRecorder from "./components/AudioRecorder";
import AudioPreview from "./components/AudioPreview";
import CallHistory from "./components/CallHistory";
import ExpandableListCard from "./components/ExpandableListCard";
import AccountSettings from "./components/AccountSettings";import AdminUsers from "./components/AdminUsers";
import { API_URL } from "./config/api";
import { PLACEHOLDER_PROSPECT_NAME, PLACEHOLDER_PHONE } from "./config/callPlaceholders";
import {apiFetch,getToken,isAuthenticated,logout,getUsername,getRole,} from "./utils/auth";
import {classificationClass,createSafeFilename,diagnosisClass,getAnalysisViewModel,getItemText,} from "./utils/analysis";
import "./App.css";

const getViewFromPath = (pathname) => {
  switch (pathname) {
    case "/":
    case "/panel":
      return "panel";

    case "/new-call":
      return "new-call";

    case "/history":
      return "history";

    case "/settings":
      return "settings";

    case "/admin-users":
      return "admin-users";

    default:
      if (pathname.startsWith("/history/")) {
        return "history";
      }

      if (pathname.startsWith("/new-call/")) {
        return "new-call";
      }

      return "panel";
  }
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
  currentStep: "record",
  activeView: getViewFromPath(window.location.pathname),
  isProcessing: false,
  showRecordingEndModal: false,
  // Fuerza un AudioRecorder nuevo (sin audio/estado de la llamada
  // anterior) solo cuando se empieza de cero explícitamente — nunca
  // durante la creación de la llamada al presionar ▶, que pasa dentro
  // de la misma sesión de grabación.
  recordingSessionKey: 0,
  callLoadError: false,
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
  if (action.type === "newCallSelected") {
    // Igual que historyCallSelected (recupera la llamada desde el backend
    // tras una recarga), pero para /new-call/:callId — se queda en la
    // vista de "nueva llamada" en vez de saltar a historial, porque no es
    // que el usuario haya entrado al historial, solo terminó de grabar.
    return {
      ...state,
      currentCall: action.call,
      analysisResult: action.result,
      isHistoryView: false,
      currentStep: "summary",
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
      currentStep: "record",
      activeView: action.view,
      isProcessing: false,
      expandedSections: {},
      showCRMDetails: false,
      showRecordingEndModal: false,
      recordingSessionKey: state.recordingSessionKey + 1,
      callLoadError: false,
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
      showRecordingEndModal: false,
    };
  }
  if (action.type === "callUpdated") {
    return {
      ...state,
      currentCall: { ...state.currentCall, ...action.call },
    };
  }
  if (action.type === "analysisReady") return { ...state, isProcessing: false, analysisResult: action.result, expandedSections: {}, showCRMDetails: false, currentStep: "summary" };
  if (action.type === "processingStarted") {
    return {
      ...state,
      isProcessing: true,
      currentStep: "process",
      showRecordingEndModal: state.currentCall?.prospect_name === PLACEHOLDER_PROSPECT_NAME,
    };
  }
  return { ...state, [action.type]: action.value };
}



function handleLogout() {
  // Operación atómica: no usa estado del componente
  logout();
  window.location.assign("/login");
}

function App() {

  const navigate = useNavigate();
  const location = useLocation();
  const { callId } = useParams();

  const [state, dispatch] = useReducer(
  appReducer,
      {
        ...initialAppState,
        activeView: getViewFromPath(window.location.pathname),
      }
    );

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
    showRecordingEndModal,
    recordingSessionKey,
    callLoadError,
  } = state;


const navigateTo = (view, { replace = false } = {}) => {
  const paths = {
    panel: "/panel",
    history: "/history",
    settings: "/settings",
    "admin-users": "/admin-users",
    "new-call": "/new-call",
  };

  const path = paths[view];

  if (!path) {
    console.warn("Vista no reconocida:", view);
    return;
  }

  navigate(path, { replace });

  dispatch({
    type: "activeView",
    value: view,
  });

  dispatch({
    type: "sidebarOpen",
    value: false,
  });
};

const [authenticated] = useState(() => isAuthenticated());

useEffect(() => {
  if (!authenticated) {
    navigate("/login", { replace: true });
  }
}, [authenticated, navigate]);

const username = getUsername();
const role = getRole();
const isAdmin = role === "admin";
const roleLabel = role === "admin" ? "Administrador" : "Setter";

  const [showUserMenu, setShowUserMenu] = useState(false);
  const [isRetryingAnalysis, setIsRetryingAnalysis] = useState(false);
  const isRetryingAnalysisRef = useRef(false);
  // Al recargar en /new-call/:callId o /history/:callId, currentCall
  // arranca en null hasta que el fetch por id resuelve — sin esto, la
  // pantalla de grabación vacía (o un hueco en blanco) alcanza a
  // destellar un instante antes de que aparezcan los datos reales. Se
  // deriva del estado ya existente (no un useState propio) para que se
  // actualice solo en cuanto el fetch llena currentCall/analysisResult.
  const isLoadingCallId = Boolean(callId) && !callLoadError && !(String(currentCall?.id) === String(callId) && analysisResult?.summary);

const userMenuRef = useRef(null);
const selectingCallRef = useRef(false);
const copyInProgressRef = useRef(false);
const downloadInProgressRef = useRef(false);

useEffect(() => {
  const handleClickOutside = (event) => {
    if (
      userMenuRef.current &&
      !userMenuRef.current.contains(event.target)
    ) {
      setShowUserMenu(false);
    }
  };

  document.addEventListener(
    "mousedown",
    handleClickOutside
  );

  return () => {
    document.removeEventListener(
      "mousedown",
      handleClickOutside
    );
  };
}, []);

useEffect(() => {
  // The browser's back/forward cache can restore this page exactly as it
  // was left — dropdown open and all — instead of a fresh render. A
  // persisted pageshow event marks that restoration; closing transient UI
  // like this menu on it keeps "going back" from looking broken.
  const handlePageShow = (event) => {
    if (event.persisted) {
      setShowUserMenu(false);
    }
  };

  window.addEventListener("pageshow", handlePageShow);

  return () => {
    window.removeEventListener("pageshow", handlePageShow);
  };
}, []);

useEffect(() => {
  const view = getViewFromPath(location.pathname);

  dispatch({
    type: "activeView",
    value: view,
  });
}, [location.pathname]);

useEffect(() => {
  if (location.pathname === "/history") {
    dispatch({
      type: "resetCall",
      view: "history",
    });
  }
}, [location.pathname]);

const analysisResultRef = useRef(null);

useEffect(() => {
  // Solo al terminar de procesar una llamada recién grabada — al abrir
  // una del historial, el usuario ya eligió verla desde arriba, saltar
  // directo al resultado se saltaría el detalle y el audio.
  if (analysisResult?.summary && !isHistoryView) {
    analysisResultRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
  }
}, [analysisResult, isHistoryView]);

const handleNewCall = () => {
  if (isProcessing) {
    return;
  }

  dispatch({ type: "resetCall", view: "new-call" });

  if (location.pathname !== "/new-call") {
    navigate("/new-call");
  }
};

  const handleToggleSidebar = () => {
    dispatch({ type: "toggleSidebar" });
  };

  const handleCopySummary = async () => {
    if (copyInProgressRef.current) return;
    copyInProgressRef.current = true;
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
      copyInProgressRef.current = false;
    }, 2500);
  };

  const handleDownloadTranscription = async () => {
    const transcriptionUrl = analysisResult?.transcription_download_url;
    if (!transcriptionUrl) {
      return;
    }

    if (downloadInProgressRef.current) return;
    downloadInProgressRef.current = true;

    try {
      const response = await apiFetch(`${API_URL}${transcriptionUrl}`, {
        headers: {
          Authorization: `Bearer ${getToken()}`,
        },
      });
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
      downloadInProgressRef.current = false;
    }, 2500);
  };

  const handleRetryAnalysis = async () => {
    if (!currentCall?.id || isRetryingAnalysisRef.current) {
      return;
    }

    isRetryingAnalysisRef.current = true;
    setIsRetryingAnalysis(true);
    dispatch({ type: "copyStatus", value: "Reintentando el análisis…" });

    try {
      const response = await apiFetch(`${API_URL}/api/calls/${currentCall.id}/analysis`, {
        method: "POST",
        headers: {
          Authorization: `Bearer ${getToken()}`,
        },
      });

      if (!response.ok) {
        throw new Error("No se pudo reintentar el análisis.");
      }

      const summary = await response.json();
      dispatch({
        type: "analysisReady",
        result: {
          ...analysisResult,
          summary,
          transcription_download_url: `/api/calls/${currentCall.id}/transcription/download`,
        },
      });
      dispatch({
        type: "copyStatus",
        value: summary.status === "analyzed"
          ? "Análisis actualizado correctamente."
          : summary.message,
      });

      if (currentCall?.id) {
        navigate(isHistoryView ? `/history/${currentCall.id}` : `/new-call/${currentCall.id}`, { replace: true });
      }
    } catch (error) {
      dispatch({
        type: "copyStatus",
        value: error?.message || "No se pudo reintentar el análisis.",
      });
    } finally {
      setIsRetryingAnalysis(false);
      isRetryingAnalysisRef.current = false;
    }
  };

  const ensureCall = async () => {
    if (currentCall?.id) {
      return currentCall.id;
    }

    try {
      const response = await apiFetch(`${API_URL}/api/calls`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${getToken()}`,
        },
        body: JSON.stringify({
          prospect_name: PLACEHOLDER_PROSPECT_NAME,
          phone: PLACEHOLDER_PHONE,
        }),
      });

      if (!response.ok) {
        throw new Error("No se pudo iniciar la llamada.");
      }

      const data = await response.json();
      dispatch({ type: "callCreated", call: data });
      return data.id;
    } catch (error) {
      console.error(error);
      return null;
    }
  };

  const handleCallMetadataSaved = (updatedCall) => {
    dispatch({ type: "callUpdated", call: updatedCall });
    dispatch({ type: "showRecordingEndModal", value: false });

    if (analysisResult?.summary?.status === "analyzed") {
      void handleRetryAnalysis();
    }
  };

const handleSelectCall = async (callId,signal,shouldNavigate = true,useSelectionGuard = true,view = "history") => {

  if (useSelectionGuard) {
  if (selectingCallRef.current) return;
  selectingCallRef.current = true;
}

  try {
    const response = await apiFetch(`${API_URL}/api/calls/${callId}`, {
      signal,
      headers: {
        Authorization: `Bearer ${getToken()}`,
      },
    });

    dispatch({ type: "callLoadError", value: false });

    if (!response.ok) {
      throw new Error("No se pudo cargar la llamada.");
    }

    const callDetail = await response.json();

    if (signal && signal.aborted) {
      return;
    }

    if (shouldNavigate) {
      navigate(`/history/${callId}`);
    }

    dispatch({
      type: view === "new-call" ? "newCallSelected" : "historyCallSelected",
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
        transcription_download_url: `/api/calls/${callId}/transcription/download`,
      },
    });
  } catch (error) {
    if (error.name === "AbortError") return;
    console.error("Error al cargar la llamada:", error);
    dispatch({ type: "callLoadError", value: true });
  } finally {
  selectingCallRef.current = false;
}
};

useEffect(() => {
  const controller = new AbortController();

  if (!callId) {
    return () => controller.abort();
  }

  const isNewCallRoute = location.pathname.startsWith("/new-call/");

  // Si este cambio de callId viene de nuestro propio navigate justo al
  // terminar de grabar (no de una recarga), el estado en memoria ya tiene
  // el resultado correcto — pedirlo de nuevo al backend es redundante y
  // de paso dispararía un re-render innecesario del bloque de audio.
  if (
    isNewCallRoute &&
    String(currentCall?.id) === String(callId) &&
    analysisResult?.summary
  ) {
    return () => controller.abort();
  }

  void handleSelectCall(callId,controller.signal,false,false,isNewCallRoute ? "new-call" : "history");

  return () => controller.abort();
  // handleSelectCall se recrea en cada render (no usa useCallback) — solo
  // debe volver a correr cuando cambia el id de la URL, no en cada render.
  // eslint-disable-next-line react-hooks/exhaustive-deps
}, [callId]);

  const handleProcessingStarted = () => {
    dispatch({ type: "processingStarted" });
  };

  const handleAnalysisReady = (result) => {
    dispatch({ type: "analysisReady", result });

    // La URL se quedaba en /new-call todo el tiempo, grabando, procesando
    // y hasta con el resultado ya listo — recargar la página en ese punto
    // no tenía forma de saber qué llamada era y regresaba a grabar de
    // cero. Al terminar, la URL pasa a apuntar a esta llamada específica
    // (/new-call/:id, no /history/:id — recargar ahí sí sabe recuperar la
    // llamada por su id igual que el historial, pero sin saltar a la vista
    // de historial: el usuario no fue al historial, solo terminó de
    // grabar, así que la barra lateral y el resto de la pantalla se
    // quedan como están).
    //
    // Se usa result.call_id (lo que manda el backend), no currentCall —
    // este callback llega desde el onstop del MediaRecorder, que se asigna
    // una sola vez al empezar a grabar y queda con el closure de ese
    // momento. Si la llamada se creó justo al presionar grabar (flujo de
    // "crear al vuelo"), ese closure todavía tenía currentCall en null, y
    // el navigate nunca se disparaba aunque el resto de la pantalla sí se
    // actualizara con el estado más reciente.
    if (result?.call_id) {
      navigate(`/new-call/${result.call_id}`, { replace: true });
    }
  };



  // Fetch global total of calls on app start so UI can show it immediately

  const {
    diagnosisInfo,
    isEvaluable,
    scoreTotal,
    diagnosisLabel,
    summaryGeneralText,
    crmSummaryText,
    nextActionText,
    executiveSummaryText,
    evaluatedQuestions,
    filterScores,
    greenFlags,
    redFlags,
    pendingQuestions,
    insufficientInfo,
    motivoNoEvaluable,
  } = getAnalysisViewModel(analysisResult);

  const getQuestionByCode = (code) =>
  evaluatedQuestions.find(
    (question) => question?.codigo_pregunta === code
  ) || null;

  const toggleSection = (section) => {
    dispatch({ type: "toggleSection", section });
  };

  const summaryLabelText = summaryGeneralText
    ? "Resumen general"
    : crmSummaryText
    ? "Resumen para CRM"
    : "Resumen";

  
  if (!authenticated) {
    return null;
  }

  return (
    <div className={`app-shell ${sidebarCollapsed ? "collapsed" : ""}`}>
      <Sidebar
        isOpen={sidebarOpen}
        collapsed={sidebarCollapsed}
        activeView={activeView}
        onNavigate={(view) => {
          if (view === "new-call") {
            dispatch({ type: "resetCall", view: "new-call" });
            navigate("/new-call");
          } else {
            navigateTo(view);
          }

          dispatch({ type: "sidebarOpen", value: false });
        }}
        onClose={() => dispatch({ type: "sidebarOpen", value: false })}
        onToggleCollapse={handleToggleSidebar}

      />

      <header className="global-topbar">
        <div className="global-topbar-left">
          <button
            type="button"
            className="mobile-menu-btn"
            onClick={() => dispatch({ type: "sidebarOpen", value: !sidebarOpen })}
            aria-label={sidebarOpen ? "Cerrar menú lateral" : "Abrir menú lateral"}
            aria-expanded={sidebarOpen}
          >
            ☰
          </button>

          <h2>ProspectIA</h2>
        </div>

      <div className="topbar-user"
       ref={userMenuRef}
      >
        <button
          className="user-menu-button"
          onClick={() => setShowUserMenu(!showUserMenu)}
          aria-haspopup="true"
          aria-expanded={showUserMenu}
          aria-label={`Menú de ${username}`}
        >
          <span className="user-menu-avatar" aria-hidden="true">
            {username.charAt(0).toUpperCase()}
          </span>
          <span className="user-menu-name">{username}</span>
          <span className="user-menu-kebab" aria-hidden="true">⋮</span>
        </button>

        {showUserMenu && (
          <div className="user-dropdown">
            <div className="user-dropdown-header">
              <span className="user-dropdown-avatar" aria-hidden="true">
                {username.charAt(0).toUpperCase()}
              </span>

              <div className="user-dropdown-identity">
                <strong className="user-dropdown-name">{username}</strong>
                <span className="user-dropdown-role">{roleLabel}</span>
              </div>
            </div>

            <div className="user-dropdown-divider" />

            <button
              onClick={() =>
                dispatch({
                  type: "activeView",
                  value: "settings",
                })
              }
            >
              Configuración
            </button>

            <button onClick={handleLogout}>
              Cerrar sesión
            </button>
          </div>
        )}
      </div>
      </header>

      <main className={`main-area ${sidebarCollapsed ? "sidebar-collapsed" : ""}`}>
        <div className="page-content">
          <section className="page-grid single-column">
          <div className="main-column">
            {activeView === "new-call" && (
              <WorkflowPanel currentStep={currentStep} isHistoryView={false} />
            )}

            {activeView === "panel" && (
              <Panel
                onNewCall={handleNewCall}
                onHistory={() => navigateTo("history")}
                onSettings={() => navigateTo("settings")}
              />
            )}


            {activeView === "history" && !callId && (
              <CallHistory onSelectCall={handleSelectCall} />
            )}

            {activeView === "settings" && (
              <AccountSettings
                onManageUsers={() => navigateTo("admin-users")}
              />
            )}

            {activeView === "admin-users" && isAdmin && (
              <AdminUsers
                onBack={() => navigateTo("settings")}
              />
            )}

            {(
              activeView === "new-call" ||
              (activeView === "history" && currentCall && callId)
            ) && (
              <>
                {activeView === "history" && isHistoryView && (
                  <button
                    type="button"
                    className="back-to-history-btn"
                    onClick={() => {
                      dispatch({
                        type: "resetCall",
                        view: "history",
                      });
                      navigate("/history");
                    }}
                  >
                    Volver al historial
                  </button>
                )}

                {currentCall && (isHistoryView || analysisResult?.summary) && (
                  <section className="content-card call-summary">
                    <div className="card-title-row">
                      <h2>Detalle de llamada</h2>
                    </div>

                    <div className="summary-grid">
                      <p>
                        <strong>ID:</strong> {currentCall.id}
                      </p>

                      <p>
                        <strong>Prospecto:</strong>{" "}
                        {currentCall.prospect_name === PLACEHOLDER_PROSPECT_NAME
                          ? "Sin datos aún"
                          : currentCall.prospect_name}
                      </p>

                      <p>
                        <strong>Teléfono:</strong>{" "}
                        {!currentCall.phone || currentCall.phone === PLACEHOLDER_PHONE ? "—" : currentCall.phone}
                      </p>

                      <p>
                        <strong>Empresa:</strong>{" "}
                        {currentCall.company && currentCall.company !== "N/A"
                          ? currentCall.company
                          : "N/A"}
                      </p>
                    </div>
                  </section>
                )}

                {/*
                  currentCall.audio_filename solo llega por una recarga en
                  frío (historyCallSelected/newCallSelected trajeron la
                  llamada del backend) — una grabación recién terminada en
                  esta misma sesión no lo trae, así que en ese caso sigue
                  mostrando el AudioRecorder (que ya tiene su propio audio
                  guardado localmente) en vez de pisarlo con este bloque.
                */}
                {callLoadError ? (
                  <section className="content-card recording-card recording-panel-fill">
                    <div className="processing-state">
                      <p className="processing-title">No se pudo cargar la llamada</p>
                      <p className="processing-subtitle">Revisa tu conexión e intenta de nuevo.</p>
                      <button
                        type="button"
                        className="btn-secondary"
                        onClick={() => {
                          dispatch({ type: "callLoadError", value: false });
                          void handleSelectCall(callId, undefined, false, false, location.pathname.startsWith("/new-call/") ? "new-call" : "history");
                        }}
                      >
                        Reintentar
                      </button>
                    </div>
                  </section>
                ) : isLoadingCallId ? (
                  <section className="content-card recording-card recording-panel-fill">
                    <div className="processing-state">
                      <span className="processing-spinner" aria-hidden="true" />
                      <p className="processing-title">Cargando llamada…</p>
                    </div>
                  </section>
                ) : (isHistoryView || currentCall?.audio_filename) ? (
                  currentCall.audio_filename && (
                  <section className="content-card recording-card">
                    <AudioPreview
                      streamUrl={`/api/calls/${currentCall.id}/audio/stream`}
                      downloadUrl={`/api/calls/${currentCall.id}/audio/download`}
                      filename={currentCall.audio_filename}
                    />
                  </section>
                  )
                ) : (
                  <AudioRecorder
                    key={recordingSessionKey}
                    callId={currentCall?.id ?? null}
                    prospectName={currentCall?.prospect_name}
                    onEnsureCall={ensureCall}
                    onProcessingStarted={handleProcessingStarted}
                    onAnalysisReady={handleAnalysisReady}
                    onRecordingStarted={(data) => dispatch({ type: "callUpdated", call: data })}
                  />
                )}

                {!isHistoryView && currentCall && showRecordingEndModal && (
                  <div className="modal-overlay" role="dialog" aria-modal="true">
                    <div className="modal-box modal-box-compact content-card">
                      <CallQuickForm
                        call={currentCall}
                        onSaved={handleCallMetadataSaved}
                        onSkip={() =>
                          dispatch({ type: "showRecordingEndModal", value: false })
                        }
                      />
                    </div>
                  </div>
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
                        <button
                          type="button"
                          className="btn-secondary"
                          onClick={handleRetryAnalysis}
                          disabled={isRetryingAnalysis}
                        >
                          {isRetryingAnalysis ? "Reintentando…" : "Reintentar análisis"}
                        </button>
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
                              <div className={`overview-diagnosis-card ${diagnosisClass(diagnosisLabel)}`}>
                                <div className="overview-label">
                                  Diagnóstico
                                </div>

                                <div className="diagnosis-value">
                                  <span className="diagnosis-icon" aria-hidden="true">
                                    {diagnosisClass(diagnosisLabel) === "ideal" && "✓"}
                                    {diagnosisClass(diagnosisLabel) === "potential" && "↗"}
                                    {diagnosisClass(diagnosisLabel) === "doubtful" && "?"}
                                    {diagnosisClass(diagnosisLabel) === "not-fit" && "!"}
                                    {diagnosisClass(diagnosisLabel) === "insufficient" && "–"}
                                  </span>

                                  <span>{diagnosisLabel}</span>
                                </div>
                              </div>

                              <div className="overview-score-card">
                                <div className="overview-label">
                                  Puntuación
                                </div>

                                <div className="score-large">
                                  {scoreTotal} <small>/ 15</small>
                                </div>

                                <div className="score-label">
                                  Green Flags identificadas
                                </div>
                              </div>
                            </div>

                            <div className="analysis-interpretation">
                              {diagnosisInfo.interpretacion ||
                                "Revisa las señales identificadas antes de registrar la llamada en el CRM."}
                            </div>

                            <div className="filter-cards">
                              {filterScores.map(({ name, score, questions }) => {
                                const isExpanded = Boolean(
                                  expandedSections[`filter-${name}`]
                                );

                                return (
                                  <div
                                    className={`filter-card ${
                                      isExpanded ? "expanded" : ""
                                    }`}
                                    key={name}
                                  >
                                    <button
                                      type="button"
                                      className="expandable-card-toggle"
                                      onClick={() =>
                                        toggleSection(`filter-${name}`)
                                      }
                                      aria-expanded={isExpanded}
                                    >
                                      <span>{name}</span>
                                      <strong>{score}/5</strong>
                                      <span aria-hidden="true">
                                        {isExpanded ? "⌃" : "⌄"}
                                      </span>
                                    </button>

                                    <div className="filter-card-line">
                                      <div
                                        className="filter-card-fill"
                                        style={{ width: `${score * 20}%` }}
                                      />
                                    </div>

                                    {isExpanded && (
                                      <div className="question-list">
                                        {questions.map((question) => (
                                          <article
                                            className="question-item"
                                            key={question.codigo_pregunta}
                                          >
                                            <div className="question-item-heading">
                                              <strong>
                                                {question.codigo_pregunta}
                                              </strong>

                                              <span
                                                className={`classification-dot ${classificationClass(
                                                  question.clasificacion
                                                )}`}
                                              />

                                              {question.clasificacion ||
                                                "Sin clasificación"}
                                            </div>

                                            <p className="question-text">
                                              {question.pregunta}
                                            </p>

                                            {question.evidencia && (
                                              <p>
                                                <b>Evidencia:</b>{" "}
                                                {question.evidencia}
                                              </p>
                                            )}

                                            {question.justificacion && (
                                              <p>
                                                <b>Justificación:</b>{" "}
                                                {question.justificacion}
                                              </p>
                                            )}
                                          </article>
                                        ))}

                                        {!questions.length && (
                                          <p className="empty-detail">
                                            No hay preguntas evaluadas para este filtro.
                                          </p>
                                        )}
                                      </div>
                                    )}
                                  </div>
                                );
                              })}
                            </div>
                          </>
                        )}

                        <ExpandableListCard
                          title={`Green Flags (${greenFlags.length})`}
                          subtitle="Señales positivas"
                          items={greenFlags}
                          icon="✓"
                          sectionKey="greenFlags"
                          expandedSections={expandedSections}
                          toggleSection={toggleSection}
                          getItemText={getItemText}
                          getQuestionByCode={getQuestionByCode}
                        />

                        <ExpandableListCard
                          title={`Red Flags (${redFlags.length})`}
                          subtitle="Riesgos identificados"
                          items={redFlags}
                          icon="!"
                          sectionKey="red-flags"
                          expandedSections={expandedSections}
                          toggleSection={toggleSection}
                          getItemText={getItemText}
                          getQuestionByCode={getQuestionByCode}
                          emptyMessage="No se identificaron Red Flags en esta llamada."
                        />

                        {pendingQuestions.length > 0 && (
                          <ExpandableListCard
                            title={`Preguntas no realizadas (${pendingQuestions.length})`}
                            subtitle="Aspectos que no se cubrieron durante la llamada"
                            items={pendingQuestions}
                            icon="?"
                            sectionKey="pending"
                            expandedSections={expandedSections}
                            toggleSection={toggleSection}
                            getItemText={getItemText}
                            getQuestionByCode={getQuestionByCode}
                          />
                        )}

                        {insufficientInfo.length > 0 && (
                          <ExpandableListCard
                            title={`Información insuficiente (${insufficientInfo.length})`}
                            subtitle="Aspectos que requieren mayor exploración"
                            items={insufficientInfo}
                            icon="–"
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
                              <span className="analysis-summary-label">
                                {summaryLabelText}
                              </span>
                            </div>

                            <div className="executive-summary-content">
                              {executiveSummaryText}
                            </div>
                          </div>
                        )}

                        {nextActionText && (
                          <div className="next-step-card">
                            <div className="next-step-label">
                              Próximo paso
                            </div>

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
                              {showCRMDetails
                                ? "Ocultar resumen completo para CRM"
                                : "Ver resumen completo para CRM"}
                            </button>

                            {showCRMDetails && (
                              <div className="crm-accordion-content">
                                <pre>{crmSummaryText}</pre>
                              </div>
                            )}
                          </div>
                        )}

                        {!isHistoryView && (
                          <div className="completed-call-actions">
                            <button
                              type="button"
                              className="completed-call-primary"
                              onClick={handleNewCall}
                            >
                              Nueva llamada
                            </button>

                            <button
                              type="button"
                              className="completed-call-secondary"
                              onClick={() => {
                                dispatch({ type: "resetCall", view: "history" });
                                navigateTo("history");
                              }}
                            >
                              Ver historial
                            </button>
                          </div>
                        )}
                      </div>
                    )}
                  </section>
                )}
              </>
            )}
          </div>
       </section>
      </div>

      <footer className="app-footer">
        ProspectIA © 2026 | Plataforma inteligente para el análisis de llamadas.
      </footer>
    </main>
  </div>
  );
}

export default App;
