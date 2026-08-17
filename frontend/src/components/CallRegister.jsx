import { useState } from "react";
import { API_URL } from "../config/api";
import { getToken } from "../utils/auth";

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
    setter: "",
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

    const prospectName = formData.prospect_name.trim();
    const phone = formData.phone.trim();
    const setter = formData.setter.trim();

    if (!prospectName || !phone || !setter) {
      setMessageType("danger");
      setMessage(
        "Completa la información requerida para continuar."
      );
      return;
    }

    try {
      setIsSubmitting(true);
      setMessageType("info");
      setMessage("Guardando información de la llamada...");

      const payload = {
        ...formData,
        prospect_name: prospectName,
        phone,
        setter,
        company: formData.company.trim(),
        initial_notes: formData.initial_notes.trim(),
        call_datetime: formData.call_datetime || null,
      };

      const response = await fetch(`${API_URL}/api/calls`, {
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
              placeholder="+52 55 1234 5678"
            />
          </label>

          <label>
            Setter responsable *
            <input
              type="text"
              name="setter"
              value={formData.setter}
              onChange={handleChange}
              required
              maxLength={100}
              placeholder="Ej. Ana"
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
          Los campos nombre del prospecto, teléfono y setter son necesarios para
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
