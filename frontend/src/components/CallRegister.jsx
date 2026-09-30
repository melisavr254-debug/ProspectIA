import { useState } from "react";
import { API_URL } from "../config/api";
import { apiFetch, getToken, getUsername } from "../utils/auth";
import { validateCallForm } from "../utils/validation";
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

export default function CallRegister({ call, onSaved }) {
  const [formData, setFormData] = useState({
    prospect_name: call.prospect_name === PLACEHOLDER_PROSPECT_NAME ? "" : call.prospect_name,
    phone: call.phone === PLACEHOLDER_PHONE ? "" : call.phone,
    company: call.company && call.company !== "N/A" ? call.company : "",
    setter: getUsername(),
    call_datetime: toLocalDateTimeInputValue(call.call_datetime),
    initial_notes: "",
  });

  const [message, setMessage] = useState("");
  const [messageType, setMessageType] = useState("info");
  const [isSubmitting, setIsSubmitting] = useState(false);

  const handleChange = (event) => {
    const { name, value } = event.target;

    setFormData((currentData) => ({
      ...currentData,
      [name]: value,
    }));
  };

  const handleSubmit = async (event) => {
    event.preventDefault();

    const validation = validateCallForm(formData);
    if (validation.error) {
      setMessageType("danger");
      setMessage(validation.error);
      return;
    }

    try {
      setIsSubmitting(true);
      setMessageType("info");
      setMessage("Guardando datos del prospecto...");

      const payload = validation.value;

      const response = await apiFetch(`${API_URL}/api/calls/${call.id}`, {
        method: "PUT",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${getToken()}`,
        },
        body: JSON.stringify(payload),
      });

      if (!response.ok) {
        throw new Error("Error al guardar los datos de la llamada");
      }

      const data = await response.json();

      setMessageType("success");
      setMessage("Datos guardados correctamente.");

      onSaved(data);
    } catch (error) {
      console.error(error);
      setMessageType("danger");
      setMessage("No fue posible guardar los datos. Intenta nuevamente.");
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <section className="content-card">
      <div className="card-header">
        <div>
          <h2>Datos del prospecto</h2>
          <p>
            Complétalos si la llamada se concretó — no hace falta para llamadas que no contestaron.
          </p>
        </div>
      </div>

      <form onSubmit={handleSubmit} className="call-form">
        <div className="form-grid">
          <label>
            Nombre del prospecto *
            <input
              type="text"
              name="prospect_name"
              value={formData.prospect_name}
              onChange={handleChange}
              required
              maxLength={150}
              autoComplete="name"
              placeholder="Ej. Carlos Mendoza"
            />
          </label>

          <label>
            Empresa
            <input
              type="text"
              name="company"
              value={formData.company}
              onChange={handleChange}
              maxLength={150}
              autoComplete="organization"
              placeholder="Ej. TechCorp SA"
            />
          </label>

          <label>
            Teléfono *
            <input
              type="text"
              name="phone"
              value={formData.phone}
              onChange={handleChange}
              required
              maxLength={30}
              inputMode="tel"
              autoComplete="tel"
              placeholder="+52 55 1234 5678"
            />
          </label>

          <label>
            Setter responsable
            <input
              type="text"
              name="setter"
              value={formData.setter}
              readOnly
              aria-readonly="true"
            />
          </label>

          <label>
            Fecha y hora de llamada
            <input
              type="datetime-local"
              name="call_datetime"
              value={formData.call_datetime || ""}
              onChange={handleChange}
              onClick={(event) => event.currentTarget.showPicker?.()}
              onFocus={(event) => event.currentTarget.showPicker?.()}
            />
          </label>
        </div>

        <label>
          Observaciones iniciales
          <textarea
            name="initial_notes"
            value={formData.initial_notes}
            onChange={handleChange}
            maxLength={5000}
            placeholder="Contexto previo, intereses conocidos..."
          />
        </label>

        <div className="form-actions">
          <button
            type="submit"
            className="btn-primary"
            disabled={isSubmitting}
            aria-busy={isSubmitting}
          >
            {isSubmitting ? "Guardando..." : "Guardar datos"}
          </button>
        </div>
      </form>

      {message && <div className={`alert alert-${messageType}`}>{message}</div>}
    </section>
  );
}
