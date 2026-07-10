import { useState } from "react";

export default function CallRegister({ onCallCreated }) {
  const [formData, setFormData] = useState({
    prospect_name: "",
    phone: "",
    company: "",
    setter: "",
    call_datetime: "",
    initial_notes: "",
  });

  const [message, setMessage] = useState("");
  const [messageType, setMessageType] = useState("info");

  const handleChange = (event) => {
    const { name, value } = event.target;

    setFormData({
      ...formData,
      [name]: value,
    });
  };

  const handleSubmit = async (event) => {
    event.preventDefault();

    if (!formData.prospect_name || !formData.phone || !formData.setter) {
      setMessageType("danger");
      setMessage(
        "Completa los campos obligatorios: prospecto, teléfono y setter."
      );
      return;
    }

    try {
      setMessageType("info");
      setMessage("Registrando llamada...");

      const payload = {
        ...formData,
        call_datetime: formData.call_datetime || null,
      };

      const response = await fetch("http://127.0.0.1:8000/api/calls", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify(payload),
      });

      if (!response.ok) {
        throw new Error("Error al registrar la llamada");
      }

      const data = await response.json();

      setMessageType("success");
      setMessage("Llamada registrada. Ya puedes iniciar la grabación.");

      onCallCreated(data);
    } catch (error) {
      console.error(error);
      setMessageType("danger");
      setMessage("No fue posible registrar la llamada. Intenta nuevamente.");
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
              placeholder="Ej. Ana"
            />
          </label>

          <label>
            Fecha y hora de llamada
            <input
              type="datetime-local"
              name="call_datetime"
              value={formData.call_datetime}
              onChange={handleChange}
            />
          </label>
        </div>

        <label>
          Observaciones iniciales
          <textarea
            name="initial_notes"
            value={formData.initial_notes}
            onChange={handleChange}
            placeholder="Contexto previo, intereses conocidos..."
          />
        </label>

        <p className="form-help">
          Los campos nombre del prospecto, teléfono y setter son necesarios para
          iniciar la grabación.
        </p>

        <div className="form-actions">
          <button type="button" className="btn-secondary">
            Guardar datos
          </button>

          <button type="submit" className="btn-primary">
            Registrar llamada
          </button>
        </div>
      </form>

      {message && <div className={`alert alert-${messageType}`}>{message}</div>}
    </section>
  );
}