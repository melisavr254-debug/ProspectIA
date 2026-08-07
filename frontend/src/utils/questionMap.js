const QUESTION_MAP = {
  "1.1": "Problema principal",
  "1.2": "Costo del problema",
  "1.3": "Tiempo con el problema",
  "1.4": "Intentos previos",
  "1.5": "Impacto en operación",
  "2.1": "Urgencia",
  "2.4": "Presupuesto",
  "3.1": "Decisor principal",
  "3.2": "Capacidad de implementación",
  "3.3": "Coachability",
  "3.4": "Valores y cultura",
  // Agrega más mapeos según convenga
};

export function mapQuestion(codeOrText) {
  if (!codeOrText) return "—";
  // Si es clave mapeada, retorna etiqueta; si no, devuelve el texto tal cual
  return QUESTION_MAP[codeOrText] || codeOrText;
}

export default mapQuestion;
