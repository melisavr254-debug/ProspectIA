import { useState } from "react";
import { API_URL } from "../config/api";
import { apiFetch, getToken } from "../utils/auth";
import { validateCallField } from "../utils/validation";
import { PLACEHOLDER_PROSPECT_NAME, PLACEHOLDER_PHONE } from "../config/callPlaceholders";

const getCurrentLocalDateTime = () => {
  const now = new Date();
  const timezoneOffset = now.getTimezoneOffset() * 60_000;

  return new Date(now.getTime() - timezoneOffset).toISOString().slice(0, 16);
};

const toLocalDateTimeInputValue = (isoString) => {
  if (!isoString) return getCurrentLocalDateTime();

  const parsed = new Date(isoString);
  if (Number.isNaN(parsed.getTime())) return getCurrentLocalDateTime();

  const timezoneOffset = parsed.getTimezoneOffset() * 60_000;
  return new Date(parsed.getTime() - timezoneOffset).toISOString().slice(0, 16);
};

const STEPS = [
  {
    key: "prospect_name",
    question: "¿Quién contestó?",
    type: "text",
    placeholder: "Nombre del prospecto",
    autoComplete: "name",
  },
  {
    key: "phone",
    question: "¿Cuál es su teléfono? (opcional)",
    type: "tel",
    placeholder: "+52 55 1234 5678",
    autoComplete: "tel",
  },
  {
    key: "company",
    question: "¿De qué empresa? (opcional)",
    type: "text",
    placeholder: "Ej. TechCorp SA",
    autoComplete: "organization",
  },
  {
    key: "call_datetime",
    question: "Fecha y hora de la llamada",
    type: "datetime-local",
  },
  {
    key: "initial_notes",
    question: "¿Alguna nota? (opcional)",
    type: "textarea",
    placeholder: "Contexto previo, intereses conocidos...",
  },
];

// Wizard de un campo a la vez para completar los datos del prospecto justo
// al terminar de grabar — cabe en un popup chico sin abrumar con todo junto.
export default function CallQuickForm({ call, onSaved, onSkip }) {
  const [stepIndex, setStepIndex] = useState(0);
  const [values, setValues] = useState({
    prospect_name: call.prospect_name === PLACEHOLDER_PROSPECT_NAME ? "" : call.prospect_name,
    phone: call.phone === PLACEHOLDER_PHONE ? "" : call.phone,
    company: call.company && call.company !== "N/A" ? call.company : "",
    call_datetime: toLocalDateTimeInputValue(call.call_datetime),
    initial_notes: "",
  });
  const [error, setError] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);

  const step = STEPS[stepIndex];
  const isLastStep = stepIndex === STEPS.length - 1;

  const handleChange = (event) => {
    setValues((current) => ({ ...current, [step.key]: event.target.value }));
  };

  const save = async (finalValues) => {
    try {
      setIsSubmitting(true);
      setError("");

      const response = await apiFetch(`${API_URL}/api/calls/${call.id}`, {
        method: "PUT",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${getToken()}`,
        },
        body: JSON.stringify(finalValues),
      });

      if (!response.ok) {
        throw new Error("Error al guardar los datos de la llamada");
      }

      const data = await response.json();
      onSaved(data);
    } catch (err) {
      console.error(err);
      setError("No fue posible guardar los datos. Intenta nuevamente.");
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleNext = async (event) => {
    event.preventDefault();

    const validation = validateCallField(step.key, values[step.key]);
    if (validation.error) {
      setError(validation.error);
      return;
    }

    const nextValues = { ...values, [step.key]: validation.value };
    setValues(nextValues);
    setError("");

    if (!isLastStep) {
      setStepIndex((index) => index + 1);
      return;
    }

    await save({
      prospect_name: nextValues.prospect_name,
      phone: nextValues.phone,
      company: nextValues.company,
      call_datetime: nextValues.call_datetime || null,
      initial_notes: nextValues.initial_notes,
    });
  };

  const handleBack = () => {
    setError("");
    setStepIndex((index) => Math.max(0, index - 1));
  };

  return (
    <form onSubmit={handleNext} className="quick-form call-form">
      <div className="quick-form-progress">
        Paso {stepIndex + 1} de {STEPS.length}
      </div>

      <label className="quick-form-question">
        <span id="quick-form-heading">{step.question}</span>
        {step.type === "textarea" ? (
          <textarea
            key={step.key}
            value={values[step.key]}
            onChange={handleChange}
            maxLength={5000}
            placeholder={step.placeholder}
            autoFocus
          />
        ) : (
          <input
            key={step.key}
            type={step.type}
            value={values[step.key]}
            onChange={handleChange}
            placeholder={step.placeholder}
            autoComplete={step.autoComplete}
            autoFocus
            onClick={
              step.type === "datetime-local"
                ? (event) => event.currentTarget.showPicker?.()
                : undefined
            }
          />
        )}
      </label>

      {error && <p className="quick-form-error" role="alert" aria-live="polite">{error}</p>}

      <div className="quick-form-actions">
        {stepIndex > 0 && (
          <button
            type="button"
            className="btn-secondary"
            onClick={handleBack}
            disabled={isSubmitting}
          >
            Atrás
          </button>
        )}

        <button type="submit" className="btn-primary" disabled={isSubmitting}>
          {isLastStep ? (isSubmitting ? "Guardando..." : "Guardar") : "Siguiente"}
        </button>
      </div>

      <button
        type="button"
        className="quick-form-skip"
        onClick={onSkip}
        disabled={isSubmitting}
      >
        No contestó — omitir
      </button>
    </form>
  );
}
