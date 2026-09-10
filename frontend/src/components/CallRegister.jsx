import { useState } from "react";
import { API_URL } from "../config/api";
import { apiFetch, getToken, getUsername } from "../utils/auth";
import { validateCallForm } from "../utils/validation";

const getCurrentLocalDateTime = () => {
  const now = new Date();
  const timezoneOffset = now.getTimezoneOffset() * 60_000;

  return new Date(now.getTime() - timezoneOffset).toISOString().slice(0, 16);
};

export default function CallRegister({ onCallCreated }) {
  const [formData, setFormData] = useState({
    prospect_name: "",
    phone: "",
    company: "",
    setter: getUsername(),
    call_datetime: getCurrentLocalDateTime(),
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
      setMessage("Guardando información de la llamada...");

      const payload = validation.value;

      const response = await apiFetch(`${API_URL}/api/calls`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${getToken()}`,
        },
        body: JSON.stringify(payload),
      });

      if (!response.ok) {
        throw new Error("Error al registrar la llamada");
      }

      const data = await response.json();

      setMessageType("success");
      setMessage("Llamada registrada correctamente.");

      onCallCreated(data);
    } catch (error) {
      console.error(error);
      setMessageType("danger");
      setMessage("No fue posible registrar la llamada. Intenta nuevamente.");
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <section className="content-card">
      <div className="card-header">
        <div>
          <h2>Registro de llamada</h2>
          <p>
            Ingresa los datos iniciales para comenzar la grabación y análisis.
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

        <p className="form-help">
          Los campos nombre del prospecto y teléfono  son necesarios para
          iniciar la grabación.
        </p>

        <div className="form-actions">
          <button
            type="submit"
            className="btn-primary"
            disabled={isSubmitting}
            aria-busy={isSubmitting}
          >
            {isSubmitting ? "Guardando..." : "Continuar a grabación"}
          </button>
        </div>
      </form>

      {message && <div className={`alert alert-${messageType}`}>{message}</div>}
    </section>
  );
}
