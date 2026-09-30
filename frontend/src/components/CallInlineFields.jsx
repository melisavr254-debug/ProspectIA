import { useRef, useState } from "react";
import { API_URL } from "../config/api";
import { apiFetch, getToken } from "../utils/auth";
import { validateCallField } from "../utils/validation";
import { PLACEHOLDER_PROSPECT_NAME, PLACEHOLDER_PHONE } from "../config/callPlaceholders";

const fieldsFromCall = (call) => ({
  prospect_name: call.prospect_name === PLACEHOLDER_PROSPECT_NAME ? "" : call.prospect_name,
  phone: call.phone === PLACEHOLDER_PHONE ? "" : call.phone,
  company: call.company && call.company !== "N/A" ? call.company : "",
});

// Campos del prospecto siempre visibles y editables directo en la tarjeta de
// detalle — se guardan solos al salir del campo (blur), sin botón ni modo
// de edición aparte. Cada campo se manda por separado (PUT parcial) para no
// tocar la fecha/notas que ya se guardaron por otro lado.
// El padre monta esto con key={call.id}, así que una llamada distinta ya
// remonta el componente solo — no hace falta re-sincronizar por efecto.
export default function CallInlineFields({ call, onSaved }) {
  const [values, setValues] = useState(() => fieldsFromCall(call));
  const [errors, setErrors] = useState({});
  const [savingField, setSavingField] = useState(null);
  const savedValuesRef = useRef(fieldsFromCall(call));

  const handleChange = (key) => (event) => {
    setValues((current) => ({ ...current, [key]: event.target.value }));
  };

  const handleBlur = async (key) => {
    const raw = values[key];

    if (raw === savedValuesRef.current[key]) {
      return;
    }

    const validation = validateCallField(key, raw);
    if (validation.error) {
      setErrors((current) => ({ ...current, [key]: validation.error }));
      return;
    }

    setErrors((current) => ({ ...current, [key]: "" }));
    setSavingField(key);

    try {
      const response = await apiFetch(`${API_URL}/api/calls/${call.id}`, {
        method: "PUT",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${getToken()}`,
        },
        body: JSON.stringify({ [key]: validation.value }),
      });

      if (!response.ok) {
        throw new Error("No se pudo guardar el cambio");
      }

      const data = await response.json();
      savedValuesRef.current = { ...savedValuesRef.current, [key]: validation.value };
      onSaved(data);
    } catch (error) {
      console.error(error);
      setErrors((current) => ({
        ...current,
        [key]: "No se pudo guardar. Intenta de nuevo.",
      }));
    } finally {
      setSavingField((current) => (current === key ? null : current));
    }
  };

  const fields = [
    { key: "prospect_name", label: "Prospecto", placeholder: "Nombre del prospecto", type: "text", maxLength: 150 },
    { key: "phone", label: "Teléfono", placeholder: "+52 55 1234 5678", type: "tel", maxLength: 30 },
    { key: "company", label: "Empresa", placeholder: "Ej. TechCorp SA", type: "text", maxLength: 150 },
  ];

  return (
    <div className="inline-fields">
      {fields.map((field) => (
        <label className="inline-field" key={field.key}>
          <span>{field.label}</span>
          <input
            type={field.type}
            value={values[field.key]}
            onChange={handleChange(field.key)}
            onBlur={() => handleBlur(field.key)}
            placeholder={field.placeholder}
            maxLength={field.maxLength}
            inputMode={field.type === "tel" ? "tel" : undefined}
          />
          {savingField === field.key && (
            <small className="inline-field-status">Guardando…</small>
          )}
          {errors[field.key] && (
            <small className="inline-field-error">{errors[field.key]}</small>
          )}
        </label>
      ))}
    </div>
  );
}
