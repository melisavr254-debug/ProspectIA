export const createSafeFilename = (value) => (value || "prospecto")
  .trim()
  .replace(/\s+/g, "_")
  .replace(/[^a-zA-Z0-9_-]/g, "")
  .substring(0, 60);

export const getItemText = (item) => {
  if (typeof item === "string") return item;
  return item?.codigo_pregunta || item?.pregunta || item?.descripcion || item?.justificacion || "";
};

export const classificationClass = (classification) => {
  if (classification === "Green Flag") return "green";
  if (classification === "Red Flag") return "red";
  if (classification === "Información insuficiente") return "yellow";
  return "neutral";
};

export const diagnosisClass = (diagnosis) => {
  const normalized = String(diagnosis || "").trim().toLowerCase();

  if (normalized.includes("cliente ideal")) return "ideal";
  if (normalized.includes("potencial")) return "potential";
  if (normalized.includes("dudoso")) return "doubtful";
  if (normalized.includes("no es fit") || normalized.includes("no fit")) return "not-fit";
  if (normalized.includes("información insuficiente")) return "insufficient";

  return "neutral";
};

export const getAnalysisViewModel = (analysisResult) => {
  const aiJson = analysisResult?.summary?.ai_json ?? {};
  const diagnosisInfo = aiJson.diagnostico_prospecto ?? {};
  const classificationLabel = (
    diagnosisInfo.clasificacion ||
    diagnosisInfo.clasificacion_prospecto ||
    diagnosisInfo.clasificacion_analisis ||
    aiJson.clasificacion ||
    aiJson.clasificacion_prospecto ||
    aiJson.clasificacion_analisis ||
    ""
  ).toString().trim();
  const isEvaluable = diagnosisInfo.llamada_evaluable === true ||
    ["true", "yes", "si", "sí"].includes(
      String(diagnosisInfo.llamada_evaluable).trim().toLowerCase(),
    );
  const scoreTotal = typeof diagnosisInfo.puntuacion_total === "number"
    ? diagnosisInfo.puntuacion_total
    : analysisResult?.summary?.score ?? 0;
  const diagnosisText = diagnosisInfo.diagnostico || analysisResult?.summary?.diagnosis || "";
  const rawDiagnosisLabel =
  diagnosisText ||
  classificationLabel ||
  "";

const normalizedDiagnosis = rawDiagnosisLabel
  .toString()
  .trim()
  .toLowerCase();

const diagnosisLabel = !isEvaluable
  ? "Información insuficiente"
  : normalizedDiagnosis.includes("cliente ideal")
    ? "Cliente Ideal"
    : normalizedDiagnosis.includes("potencial")
      ? "Potencial"
      : normalizedDiagnosis.includes("dudoso")
        ? "Dudoso"
        : normalizedDiagnosis.includes("no es fit") ||
          normalizedDiagnosis.includes("no fit")
          ? "No es Fit"
          // El backend (SummaryValidator) siempre manda diagnostico_prospecto.diagnostico
          // ya calculado con el rubric vigente (ver QualificationRubric.diagnosis_for) —
          // este fallback numérico asumía la escala fija de 15 puntos de antes, que ya
          // no aplica necesariamente (el rubric es configurable). Si por alguna razón no
          // llega texto, no hay forma confiable de adivinar la etiqueta correcta.
          : "Sin diagnóstico";
  const summaryGeneralText = aiJson.resumen_general?.trim() || aiJson.resumen_ejecutivo?.trim() || "";
  const rawCrm = analysisResult?.summary?.crm_summary?.trim() || aiJson.resumen_para_crm?.trim() || "";
  // Normalizar posibles duplicados completos concatenados por el backend o la IA.
  const normalizeCrm = (text) => {
    if (!text) return "";
    const trimmed = text.trim();
    const header = "DATOS DE IDENTIFICACIÓN";
    const secondHeaderIndex = trimmed.indexOf(header, header.length);
    if (secondHeaderIndex > 0) {
      const first = trimmed.slice(0, secondHeaderIndex).trim();
      const second = trimmed.slice(secondHeaderIndex).trim();
      if (first === second) return first;
    }
    return trimmed;
  };
  const crmSummaryText = normalizeCrm(rawCrm);
  const nextActionText = aiJson.proxima_accion?.trim() || aiJson.proxima_accion_sugerida?.trim() || "";
  const followUpNotes = Array.isArray(aiJson.notas_seguimiento)
    ? aiJson.notas_seguimiento.filter((nota) => typeof nota === "string" && nota.trim())
    : [];
  const evaluatedQuestions = Array.isArray(aiJson.preguntas_evaluadas) ? aiJson.preguntas_evaluadas : [];
  // Los filtros (nombres, cuántos y preguntas por filtro) ya no son una
  // lista fija: el rubric de calificación es editable desde el panel de
  // admin (ver docs/arquitectura.md, sección "Rúbrica configurable"), así
  // que se derivan de lo que esta llamada específica trae en su propio
  // ai_json — esto hace que una llamada vieja (3 filtros x 5) y una nueva
  // (la cantidad que sea) se rendericen correctas sin tocar este código.
  const filterScores = (Array.isArray(aiJson.puntuacion_por_filtro) ? aiJson.puntuacion_por_filtro : [])
    .filter((item) => item && typeof item.filtro === "string")
    .map((item) => {
      const filterName = item.filtro;
      const max = typeof item.total_preguntas === "number" ? item.total_preguntas : 0;
      const questions = evaluatedQuestions.filter((q) => q?.filtro === filterName);
      const score = Number(item.green_flags ?? questions.filter((q) => q?.clasificacion === "Green Flag").length) || 0;
      return { name: filterName, score: max > 0 ? Math.min(score, max) : score, max, questions };
    });
  const setterRating = aiJson.calificacion_setter ?? {};
  const coveragePercent = typeof setterRating.porcentaje_cobertura === "number"
    ? setterRating.porcentaje_cobertura
    : typeof setterRating.coverage === "number" ? setterRating.coverage : null;
  const questionsDone = typeof setterRating.preguntas_realizadas === "number" ? setterRating.preguntas_realizadas : null;
  const questionsPartial = typeof setterRating.preguntas_abordadas_parcialmente === "number" ? setterRating.preguntas_abordadas_parcialmente : null;

  // Evitar mostrar el mismo texto dos veces: si `crmSummaryText` ya contiene
  // el `summaryGeneralText`, no exponerlo como `executiveSummaryText`.
  const _exec = summaryGeneralText || "";
  const executiveSummaryText = _exec && crmSummaryText && crmSummaryText.includes(_exec) ? "" : _exec;

  return {
    aiJson,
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
    // Antes estas 4 listas venían de diagnostico_prospecto.green_flags/
    // red_flags/preguntas_no_realizadas/informacion_insuficiente — campos
    // que el backend ya documenta como no confiables (el modelo a veces
    // solo pone ahí códigos sueltos, desincronizados de la clasificación
    // real de cada pregunta). El backend mismo dejó de usarlos para
    // reconstruir el resumen de CRM, derivándolo de preguntas_evaluadas en
    // su lugar (ver SummaryValidator._by_classification) — esto hace lo
    // mismo aquí, para que la tarjeta visual y el texto del CRM siempre
    // coincidan.
    greenFlags: evaluatedQuestions.filter((item) => item?.clasificacion === "Green Flag"),
    redFlags: evaluatedQuestions.filter((item) => item?.clasificacion === "Red Flag"),
    pendingQuestions: evaluatedQuestions.filter((item) => item?.clasificacion === "Pregunta no realizada"),
    insufficientInfo: evaluatedQuestions.filter((item) => item?.clasificacion === "Información insuficiente"),
    coveragePercent,
    questionsDone,
    questionsPartial,
    coverageMeta: coveragePercent !== null
      ? `${coveragePercent}%${questionsDone !== null ? ` · ${questionsDone} pregunt${questionsDone === 1 ? "a" : "as"} realizadas` : ""}${questionsPartial ? ` · ${questionsPartial} parcialmente` : ""}`
      : null,
    motivoNoEvaluable: diagnosisInfo.motivo_no_evaluable?.trim() || "La transcripción no contiene información suficiente para evaluar al prospecto.",
  };
};
