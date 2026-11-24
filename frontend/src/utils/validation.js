/* eslint-disable no-control-regex -- The expression deliberately rejects control-code input. */
const CONTROL_OR_FORMAT = /[\x00-\x08\x0B\x0C\x0E-\x1F\x7F-\x9F\u200B-\u200F\u202A-\u202E\u2060\uFEFF]/u;
const DANGEROUS_TEXT_PATTERNS = [
  /<\s*\/?\s*(?:script|iframe|object|embed|svg|img|link|meta|base|form)\b/i,
  /\b(?:javascript|vbscript|data)\s*:/i,
  /(?:`[^`]*`|\$\([^)]*\)|\{\{|\}\}|<%)/u,
  /\.\.[\\/]/u,
  /(?:^|[;&|]\s*|\s)(?:sudo|rm|curl|wget|bash|sh|zsh|fish|powershell|cmd(?:\.exe)?|python(?:3)?|node|php|perl|chmod|chown)\b/i,
  /(?:&&|\|\|)/u,
  /\b(?:drop|truncate|alter|create)\s+(?:table|database|schema|user)\b|\b(?:union\s+select|delete\s+from|insert\s+into|update\s+\w+\s+set)\b/i,
  /\b(?:eval|exec|system|os\.system|subprocess)\s*\(|(?:^|\s)(?:import\s+\w+|from\s+\w+\s+import\b)|<\?php/i,
];

const normalize = (value) => String(value ?? "").normalize("NFC").trim();
const isLetter = (character) => /\p{L}|\p{M}/u.test(character);

export function validateSafeText(value, label) {
  const normalized = normalize(value);

  if (!normalized) return { value: normalized, error: `${label} es obligatorio.` };
  if (CONTROL_OR_FORMAT.test(normalized)) {
    return { value: normalized, error: `${label} contiene caracteres no permitidos.` };
  }
  if (DANGEROUS_TEXT_PATTERNS.some((pattern) => pattern.test(normalized))) {
    return { value: normalized, error: `${label} contiene código o comandos no permitidos.` };
  }
  return { value: normalized, error: "" };
}

function validatePersonName(value, label) {
  const result = validateSafeText(value, label);
  if (result.error) return result;

  if (![...result.value].every((character) => isLetter(character) || " .'-".includes(character))) {
    return { ...result, error: `${label} solo admite letras, espacios, puntos, guiones y apóstrofes.` };
  }
  return result;
}

function validateCompany(value) {
  if (!normalize(value)) return { value: "", error: "" };

  const result = validateSafeText(value, "La empresa");
  if (result.error) return result;

  if (![...result.value].every((character) => isLetter(character) || /[0-9 .,&'()/-]/u.test(character))) {
    return { ...result, error: "La empresa contiene caracteres no permitidos." };
  }
  return result;
}

function validatePhone(value) {
  if (!normalize(value)) return { value: "", error: "" };

  const result = validateSafeText(value, "El teléfono");
  if (result.error) return result;

  if (!/^[0-9 +().-]+$/u.test(result.value)) {
    return { ...result, error: "El teléfono solo admite dígitos y separadores válidos." };
  }
  const digits = [...result.value].filter((character) => /[0-9]/u.test(character)).length;
  if (result.value.split("+").length > 2 || (result.value.includes("+") && !result.value.startsWith("+")) || digits < 7 || digits > 15) {
    return { ...result, error: "El teléfono debe tener entre 7 y 15 dígitos; + solo se permite al inicio." };
  }
  return result;
}

// Valida un solo campo del formulario de llamada — usado por el wizard de
// un paso a la vez (CallQuickForm), donde cada paso solo conoce su propio
// campo. Misma lógica que validateCallForm, sin repetir las reglas.
export function validateCallField(key, value) {
  switch (key) {
    case "prospect_name":
      return validatePersonName(value, "El nombre del prospecto");
    case "phone":
      return validatePhone(value);
    case "company":
      return validateCompany(value);
    case "initial_notes":
      return normalize(value)
        ? validateSafeText(value, "Las observaciones iniciales")
        : { value: "", error: "" };
    case "call_datetime":
      return { value: value || "", error: "" };
    default:
      return { value, error: "" };
  }
}

export function validateCallForm(formData) {
  const prospect = validatePersonName(formData.prospect_name, "El nombre del prospecto");
  const company = validateCompany(formData.company);
  const phone = validatePhone(formData.phone);
  const notes = normalize(formData.initial_notes)
    ? validateSafeText(formData.initial_notes, "Las observaciones iniciales")
    : { value: "", error: "" };
  const firstError = [prospect, company, phone, notes].find((result) => result.error);

  if (firstError) return { error: firstError.error, value: null };

  return {
    error: "",
    value: {
      prospect_name: prospect.value,
      company: company.value,
      phone: phone.value,
      initial_notes: notes.value,
      call_datetime: formData.call_datetime || null,
    },
  };
}

// Mirrors _USERNAME_PATTERN in backend/app/utils/input_validation.py — a
// plain username, or an email address, 3-50 characters either way. Keep
// both in sync; this only saves a round trip, the backend is what
// actually enforces it.
const USERNAME_OR_EMAIL = new RegExp(
  "^(?:[A-Za-z0-9][A-Za-z0-9_.-]{2,49}|" +
    "[A-Za-z0-9][A-Za-z0-9_.-]{1,48}@" +
    "[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?" +
    "(?:\\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+)$",
  "u"
);

export function validateLoginForm(username, password) {
  const user = validateSafeText(username, "El usuario");
  if (user.error) return user;
  if (!USERNAME_OR_EMAIL.test(user.value)) {
    return { ...user, error: "El usuario tiene un formato no válido." };
  }
  if (!password || password.length > 128 || CONTROL_OR_FORMAT.test(password)) {
    return { value: "", error: "La contraseña tiene un formato no válido." };
  }
  return { value: user.value, error: "" };
}

export function validateSearchText(value) {
  if (!normalize(value)) return { value: "", error: "" };
  return validateSafeText(value, "La búsqueda");
}
