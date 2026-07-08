export default function WorkflowPanel({ currentStep }) {
  const steps = [
    {
      id: 1,
      title: "Registrar llamada",
      description: "Ingreso de datos iniciales",
      key: "register",
    },
    {
      id: 2,
      title: "Grabar audio",
      description: "Captura de la conversación",
      key: "record",
    },
    {
      id: 3,
      title: "Procesar con IA",
      description: "Transcripción y análisis",
      key: "process",
    },
    {
      id: 4,
      title: "Generar diagnóstico y resumen",
      description: "Copia manual al CRM",
      key: "summary",
    },
  ];

  return (
    <section className="workflow-card">
      <h3>Flujo de trabajo</h3>

      <div className="workflow-list">
        {steps.map((step) => (
          <div
            key={step.id}
            className={`workflow-step ${
              currentStep === step.key ? "active" : ""
            }`}
          >
            <span>{step.id}</span>
            <div>
              <strong>{step.title}</strong>
              <p>{step.description}</p>
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}