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
import QualificationConfig from "./components/QualificationConfig";
import { API_URL } from "./config/api";
import { PLACEHOLDER_PROSPECT_NAME, PLACEHOLDER_PHONE } from "./config/callPlaceholders";
import {apiFetch,getToken,isAuthenticated,logout,getUsername,getRole,} from "./utils/auth";
import {classificationClass,createSafeFilename,diagnosisClass,getAnalysisViewModel,getItemText,} from "./utils/analysis";
// Dividido en varios archivos por área de la app (antes un solo App.css de
// ~5100 líneas) — el orden de estos imports importa: debe ser el mismo en
// que las reglas vivían en el archivo original, para que la cascada CSS
// resuelva exactamente igual que antes.
import "./styles/shell.css";
import "./styles/analysis-result.css";
import "./styles/shell-responsive.css";
import "./styles/history.css";
import "./styles/login.css";
import "./styles/user-menu.css";
import "./styles/panel.css";
import "./styles/settings.css";
import "./styles/settings-forms.css";
import "./styles/diagnosis-cards.css";
import "./styles/responsive.css";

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

    case "/qualification-config":
      return "qualification-config";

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

const TERMINAL_CALL_STATUSES = new Set([
  "analyzed",
  "analysis_failed",
  "transcription_failed",
]);

const STATUS_FALLBACK_MESSAGES = {
  analysis_failed:
    "Audio y transcripción guardados; no fue posible generar el análisis con IA.",
  transcription_failed:
    "No fue posible transcribir el audio. Vuelve a grabar la llamada.",
};

const buildAnalysisResult = (callDetail, callId) => ({
  ...callDetail,
  summary: {
    status: callDetail.status,
    summary: callDetail.ai_summary || "",
    crm_summary: callDetail.crm_summary || "",
    score: callDetail.ai_score,
    diagnosis: callDetail.ai_diagnosis,
    ai_json: callDetail.ai_json,
    message:
      callDetail.analysis_failure_message || STATUS_FALLBACK_MESSAGES[callDetail.status],
  },
  transcription_download_url: `/api/calls/${callId}/transcription/download`,
});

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
  // Fuerza un AudioRecorder nuevo solo al empezar de cero explícitamente,
  // nunca durante la creación de la llamada al presionar ▶.
  recordingSessionKey: 0,
  callLoadError: false,
  isPollingAnalysis: false,
  analysisTimedOut: false,
  // Último status visto antes de rendirse (ver pollCallStatus) — decide si
  // al tardarse se puede ofrecer completar el análisis a mano o si hace
  // falta volver a grabar.
  lastKnownCallStatus: null,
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
    // Como historyCallSelected, pero se queda en "nueva llamada" en vez de
    // saltar a historial — el usuario no entró al historial, solo recargó.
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
      isPollingAnalysis: false,
      analysisTimedOut: false,
      lastKnownCallStatus: null,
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
      isPollingAnalysis: false,
      analysisTimedOut: false,
      lastKnownCallStatus: null,
    };
  }
  if (action.type === "callUpdated") {
    return {
      ...state,
      currentCall: { ...state.currentCall, ...action.call },
    };
  }
  if (action.type === "analysisReady") return { ...state, isProcessing: false, isPollingAnalysis: false, analysisTimedOut: false, lastKnownCallStatus: null, analysisResult: action.result, expandedSections: {}, showCRMDetails: false, currentStep: "summary" };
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
    isPollingAnalysis,
    analysisTimedOut,
    lastKnownCallStatus,
  } = state;


const navigateTo = (view, { replace = false } = {}) => {
  const paths = {
    panel: "/panel",
    history: "/history",
    settings: "/settings",
    "admin-users": "/admin-users",
    "qualification-config": "/qualification-config",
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
  const [isRetryingTranscription, setIsRetryingTranscription] = useState(false);
  const isRetryingTranscriptionRef = useRef(false);
  const isLoadingCallId = Boolean(callId) && !callLoadError && !(
    String(currentCall?.id) === String(callId) &&
    (analysisResult?.summary || isPollingAnalysis || analysisTimedOut)
  );

const userMenuRef = useRef(null);
const quickFormModalRef = useRef(null);
const selectingCallRef = useRef(false);
const copyInProgressRef = useRef(false);
const downloadInProgressRef = useRef(false);
const pollGenerationRef = useRef(0);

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
  // El bfcache puede restaurar la página tal como se dejó (menú abierto y
  // todo) en vez de un render fresco — se cierra el menú en ese caso.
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
  // Solo al terminar de procesar una grabación nueva — al abrir una del
  // historial el usuario ya eligió verla, saltar al resultado se saltaría
  // el detalle y el audio.
  if (analysisResult?.summary && !isHistoryView) {
    analysisResultRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
    // Mueve el foco además del scroll — sin esto, alguien navegando con
    // teclado o lector de pantalla nunca es llevado al resultado, solo
    // quien usa mouse/táctil nota el scroll.
    analysisResultRef.current?.focus();
  }
}, [analysisResult, isHistoryView]);

const handleNewCall = () => {
  if (isProcessing) {
    return;
  }

  pollGenerationRef.current += 1;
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
    // executiveSummaryText, no summaryGeneralText: ya viene vacío cuando
    // crmSummaryBase incluye el mismo texto (ver getAnalysisViewModel) —
    // usar el campo sin filtrar aquí duplicaba "RESUMEN GENERAL" en el
    // portapapeles cada vez que el resumen de CRM ya lo traía incluido.
    const summaryText = [
      crmSummaryBase,
      executiveSummaryText && `RESUMEN GENERAL\n${executiveSummaryText}`,
      nextActionText && `PRÓXIMA ACCIÓN SUGERIDA\n${nextActionText}`,
      followUpNotes.length > 0 &&
        `NOTAS PARA SIGUIENTE CONTACTO\n${followUpNotes.map((nota) => `- ${nota}`).join("\n")}`,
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

      // La respuesta ya no trae el resultado — el análisis corre en
      // segundo plano (puede tardar varios minutos) y se entera por
      // sondeo, igual que después de subir audio. Antes esta petición se
      // quedaba esperando minutos a que el servidor respondiera, y nada
      // en la cadena de proxies delante del backend garantiza sostener
      // esa conexión abierta tanto tiempo.
      dispatch({ type: "copyStatus", value: "" });
      dispatch({ type: "analysisTimedOut", value: false });
      dispatch({ type: "lastKnownCallStatus", value: null });
      dispatch({ type: "isPollingAnalysis", value: true });
      pollGenerationRef.current += 1;
      void pollCallStatus(currentCall.id, pollGenerationRef.current);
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

  const handleRetryTranscription = async () => {
    if (!currentCall?.id || isRetryingTranscriptionRef.current) {
      return;
    }

    isRetryingTranscriptionRef.current = true;
    setIsRetryingTranscription(true);
    dispatch({ type: "copyStatus", value: "Reintentando la transcripción…" });

    try {
      const response = await apiFetch(
        `${API_URL}/api/calls/${currentCall.id}/transcription/retry`,
        {
          method: "POST",
          headers: {
            Authorization: `Bearer ${getToken()}`,
          },
        },
      );

      if (!response.ok) {
        throw new Error("No se pudo reintentar la transcripción.");
      }

      dispatch({ type: "copyStatus", value: "" });
      dispatch({ type: "analysisTimedOut", value: false });
      dispatch({ type: "lastKnownCallStatus", value: null });
      dispatch({ type: "isPollingAnalysis", value: true });
      pollGenerationRef.current += 1;
      void pollCallStatus(currentCall.id, pollGenerationRef.current);
    } catch (error) {
      dispatch({
        type: "copyStatus",
        value: error?.message || "No se pudo reintentar la transcripción.",
      });
    } finally {
      setIsRetryingTranscription(false);
      isRetryingTranscriptionRef.current = false;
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

  const POLL_INTERVAL_MS = 4000;
  const POLL_MAX_WAIT_MS = 10 * 60 * 1000;

  // Subir el audio ya no espera la transcripción + análisis de IA (corren
  // después, en segundo plano) — una llamada real puede tardar minutos, y
  // mantener la petición abierta todo ese tiempo es lo que permitía que
  // Cloudflare (límite ~100s) la cortara con un 504 antes de que el
  // backend terminara. Aquí se consulta el estado hasta verlo resuelto.
  const pollCallStatus = async (callId, generation) => {
    const startedAt = Date.now();
    let lastKnownStatus = null;

    while (Date.now() - startedAt < POLL_MAX_WAIT_MS) {
      await new Promise((resolve) => setTimeout(resolve, POLL_INTERVAL_MS));

      if (pollGenerationRef.current !== generation) {
        return;
      }

      try {
        const response = await apiFetch(`${API_URL}/api/calls/${callId}`, {
          headers: { Authorization: `Bearer ${getToken()}` },
        });

        if (pollGenerationRef.current !== generation) {
          return;
        }

        if (!response.ok) {
          continue;
        }

        const callDetail = await response.json();
        lastKnownStatus = callDetail.status;

        if (TERMINAL_CALL_STATUSES.has(callDetail.status)) {
          dispatch({ type: "analysisReady", result: buildAnalysisResult(callDetail, callId) });
          return;
        }
      } catch (error) {
        console.error("Error consultando el estado de la llamada:", error);
      }
    }

    if (pollGenerationRef.current === generation) {
      dispatch({ type: "isPollingAnalysis", value: false });
      dispatch({ type: "analysisTimedOut", value: true });
      // "transcribed" significa que ya hay transcripción guardada — el
      // análisis de IA es lo único que falta, y eso SÍ se puede completar
      // a mano con /calls/:id/analysis (el mismo endpoint de "Reintentar
      // análisis"), sin necesidad de volver a grabar. "processing" (o
      // desconocido) significa que ni la transcripción llegó a guardarse
      // — ahí no hay nada que reintentar del lado del servidor.
      dispatch({ type: "lastKnownCallStatus", value: lastKnownStatus });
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

    const isTerminal = TERMINAL_CALL_STATUSES.has(callDetail.status);
    // "registered" = la llamada se creó pero nunca llegó a guardarse audio
    // (p. ej. una subida rechazada, o salir a medio grabar sin detener).
    // No es un estado terminal, pero tampoco hay nada corriendo en segundo
    // plano que esperar — sin este caso aparte, la pantalla mostraba
    // "Transcribiendo..." para siempre sobre una llamada que nunca empezó.
    const isAbandoned = callDetail.status === "registered";

    dispatch({
      type: view === "new-call" ? "newCallSelected" : "historyCallSelected",
      call: callDetail,
      result: isTerminal ? buildAnalysisResult(callDetail, callId) : null,
    });

    pollGenerationRef.current += 1;

    if (isAbandoned) {
      dispatch({ type: "lastKnownCallStatus", value: "registered" });
      dispatch({ type: "analysisTimedOut", value: true });
    } else if (!isTerminal) {
      dispatch({ type: "isPollingAnalysis", value: true });
      void pollCallStatus(callId, pollGenerationRef.current);
    }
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

  // Si este cambio de callId viene de nuestro propio navigate (grabación
  // recién terminada, no una recarga), el estado ya está siguiendo esta
  // llamada — pedirla de nuevo pisaría el poll que ya está corriendo.
  if (
    isNewCallRoute &&
    String(currentCall?.id) === String(callId) &&
    (analysisResult?.summary || isPollingAnalysis)
  ) {
    return () => controller.abort();
  }

  void handleSelectCall(callId,controller.signal,false,false,isNewCallRoute ? "new-call" : "history");

  return () => controller.abort();
  // eslint-disable-next-line react-hooks/exhaustive-deps
}, [callId]);

  const handleProcessingStarted = () => {
    dispatch({ type: "processingStarted" });
  };

  // Cierra el modal con Escape (igual que "No contestó — omitir") y
  // mantiene el foco dentro del modal mientras está abierto — sin esto,
  // Tab podía salir hacia el resto de la página detrás de él.
  const handleQuickFormModalKeyDown = (event) => {
    if (event.key === "Escape") {
      event.preventDefault();
      dispatch({ type: "showRecordingEndModal", value: false });
      return;
    }
    if (event.key !== "Tab" || !quickFormModalRef.current) {
      return;
    }

    const focusable = quickFormModalRef.current.querySelectorAll(
      'button, input, textarea, select, a[href], [tabindex]:not([tabindex="-1"])',
    );
    if (focusable.length === 0) {
      return;
    }

    const first = focusable[0];
    const last = focusable[focusable.length - 1];
    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault();
      first.focus();
    }
  };

  const handleRetryPolling = () => {
    if (!currentCall?.id) return;

    dispatch({ type: "analysisTimedOut", value: false });
    dispatch({ type: "lastKnownCallStatus", value: null });
    dispatch({ type: "isPollingAnalysis", value: true });
    pollGenerationRef.current += 1;
    void pollCallStatus(currentCall.id, pollGenerationRef.current);
  };

  const handleAnalysisReady = (result) => {
    if (!result?.call_id) {
      return;
    }

    // Se usa result.call_id, no currentCall: este callback corre dentro del
    // onstop del MediaRecorder, fijado una sola vez al grabar — si la
    // llamada se creó al vuelo, ese closure todavía tenía currentCall null.
    navigate(`/new-call/${result.call_id}`, { replace: true });

    // El audio ya está guardado en el servidor en este punto — isProcessing
    // solo necesita proteger la subida en sí (evitar abandonarla a medias
    // si el setter le da "Nueva llamada" mientras todavía sube), no los
    // minutos de transcripción + análisis que siguen después. Eso se
    // transcribe/analiza en segundo plano de forma independiente por
    // llamada, así que no hay razón para bloquear al setter de grabar la
    // siguiente mientras tanto — ver handleNewCall.
    dispatch({ type: "isProcessing", value: false });
    dispatch({ type: "isPollingAnalysis", value: true });
    pollGenerationRef.current += 1;
    void pollCallStatus(result.call_id, pollGenerationRef.current);
  };



  const {
    diagnosisInfo,
    isEvaluable,
    scoreTotal,
    diagnosisLabel,
    summaryGeneralText,
    crmSummaryText,
    nextActionText,
    followUpNotes,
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
                onManageQualificationConfig={() => navigateTo("qualification-config")}
              />
            )}

            {activeView === "admin-users" && isAdmin && (
              <AdminUsers
                onBack={() => navigateTo("settings")}
              />
            )}

            {activeView === "qualification-config" && isAdmin && (
              <QualificationConfig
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

                {/* currentCall.audio_filename solo llega por una recarga en frío */}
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
                    onProcessingFailed={() => dispatch({ type: "isProcessing", value: false })}
                    onRecordingStarted={(data) => dispatch({ type: "callUpdated", call: data })}
                  />
                )}

                {!isHistoryView && currentCall && showRecordingEndModal && (
                  <div
                    className="modal-overlay"
                    role="dialog"
                    aria-modal="true"
                    aria-labelledby="quick-form-heading"
                    ref={quickFormModalRef}
                    onKeyDown={handleQuickFormModalKeyDown}
                  >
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

                {!analysisResult?.summary && isPollingAnalysis && (
                  <section className="content-card recording-card">
                    <div className="processing-state" role="status" aria-live="polite">
                      <span className="processing-spinner" aria-hidden="true" />
                      <p className="processing-title">Transcribiendo y analizando con IA…</p>
                      <p className="processing-subtitle">
                        Puede tardar unos minutos en llamadas largas — no hace falta quedarse en esta pantalla.
                      </p>
                    </div>
                  </section>
                )}

                {!analysisResult?.summary && analysisTimedOut && (
                  <section className="content-card recording-card">
                    <div className="processing-state" role="status" aria-live="polite">
                      <p className="processing-title">
                        {lastKnownCallStatus === "registered"
                          ? "Esta llamada no tiene audio guardado"
                          : "Esto está tardando más de lo normal"}
                      </p>
                      {lastKnownCallStatus === "registered" ? (
                        <p className="processing-subtitle">
                          Nunca llegó a guardarse el audio (una subida que falló, o se salió de la
                          grabación sin detenerla). No hay nada que recuperar aquí — registra la
                          llamada de nuevo desde "Nueva llamada".
                        </p>
                      ) : lastKnownCallStatus === "transcribed" ? (
                        <>
                          <p className="processing-subtitle">
                            El audio ya se transcribió — solo falta generar el análisis de IA.
                          </p>
                          <button
                            type="button"
                            className="btn-secondary"
                            onClick={handleRetryAnalysis}
                            disabled={isRetryingAnalysis}
                          >
                            {isRetryingAnalysis ? "Generando…" : "Generar análisis ahora"}
                          </button>
                        </>
                      ) : (
                        <>
                          <p className="processing-subtitle">
                            El audio ya se guardó. Si sigue sin resolverse tras otro intento, vuelve a
                            grabar la llamada.
                          </p>
                          <button type="button" className="btn-secondary" onClick={handleRetryPolling}>
                            Verificar de nuevo
                          </button>
                        </>
                      )}
                    </div>
                  </section>
                )}

                {analysisResult?.summary && (
                  <section
                    className="content-card analysis-result"
                    ref={analysisResultRef}
                    tabIndex={-1}
                    aria-label="Resultado IA"
                  >
                    <div className="card-title-row">
                      <div>
                        <h2>Resultado IA</h2>
                        <p>
                          {analysisResult.summary.status === "analysis_failed"
                            ? "El audio y la transcripción quedaron guardados, pero el análisis no pudo completarse."
                            : analysisResult.summary.status === "transcription_failed"
                              ? "El audio quedó guardado, pero no fue posible transcribirlo."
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
                      <p className="copy-feedback" role="status" aria-live="polite">{copyStatus}</p>
                    )}

                    {analysisResult.summary.status === "analysis_failed" ||
                    analysisResult.summary.status === "transcription_failed" ? (
                      <div className="summary-grid">
                        <p>
                          <strong>Estado:</strong> Pendiente de análisis
                        </p>
                        <p>
                          <strong>Mensaje:</strong> {analysisResult.summary.message}
                        </p>
                        {analysisResult.summary.status === "analysis_failed" && (
                          <button
                            type="button"
                            className="btn-secondary"
                            onClick={handleRetryAnalysis}
                            disabled={isRetryingAnalysis}
                          >
                            {isRetryingAnalysis ? "Reintentando…" : "Reintentar análisis"}
                          </button>
                        )}
                        {analysisResult.summary.status === "transcription_failed" && (
                          <button
                            type="button"
                            className="btn-secondary"
                            onClick={handleRetryTranscription}
                            disabled={isRetryingTranscription}
                          >
                            {isRetryingTranscription ? "Reintentando…" : "Reintentar transcripción"}
                          </button>
                        )}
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

                            {followUpNotes.length > 0 && (
                              <div className="follow-up-notes-card">
                                <div className="follow-up-notes-label">
                                  Notas para el siguiente contacto
                                </div>

                                <ul>
                                  {followUpNotes.map((nota, index) => (
                                    <li key={index}>{nota}</li>
                                  ))}
                                </ul>
                              </div>
                            )}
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
                                  {scoreTotal} <small>/ {diagnosisInfo.total_preguntas ?? scoreTotal}</small>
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
                              {filterScores.map(({ name, score, max, questions }) => {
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
                                      <strong>{score}/{max}</strong>
                                      <span aria-hidden="true">
                                        {isExpanded ? "⌃" : "⌄"}
                                      </span>
                                    </button>

                                    <div className="filter-card-line">
                                      <div
                                        className="filter-card-fill"
                                        style={{ width: `${max > 0 ? (score / max) * 100 : 0}%` }}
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

                        {isEvaluable && followUpNotes.length > 0 && (
                          <div className="follow-up-notes-card">
                            <div className="follow-up-notes-label">
                              Notas para el siguiente contacto
                            </div>

                            <ul>
                              {followUpNotes.map((nota, index) => (
                                <li key={index}>{nota}</li>
                              ))}
                            </ul>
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
