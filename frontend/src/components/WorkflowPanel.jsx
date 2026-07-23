const workflowSteps = [
  {
    id: 1,
    key: "register",
    title: "Registro",
    description: "Datos del prospecto y llamada",
  },
  {
    id: 2,
    key: "record",
    title: "Grabación",
    description: "Captura de audio desde navegador",
  },
  {
    id: 3,
    key: "process",
    title: "Procesamiento",
    description: "Transcripción automática del audio",
  },
  {
    id: 4,
    key: "summary",
    title: "Resumen",
    description: "Diagnóstico y salida para CRM",
  },
];

const stepIndexes = Object.fromEntries(
  workflowSteps.map((step, index) => [step.key, index])
);

export default function WorkflowPanel({ currentStep }) {
  const currentIndex = stepIndexes[currentStep] ?? -1;

  return (
    <section className="workflow-card">
      <div className="workflow-header">
        <span>Flujo ProspectIA</span>
        <h3>Proceso de llamada</h3>
      </div>

      <div className="workflow-progress">
        {workflowSteps.map((step, index) => (
          <div className="workflow-step-group" key={step.id}>
            <div
              className={`progress-step ${step.key === currentStep ? "active" : ""} ${
                index < currentIndex ? "completed" : ""
              }`}
              title={step.description}
            >
              <span aria-label={index < currentIndex ? "Completado" : `Paso ${step.id}`}>
                {index < currentIndex ? "✓" : step.id}
              </span>
              <p>{step.title}</p>
            </div>
            {index < workflowSteps.length - 1 && (
              <div className="progress-line" aria-hidden="true" />
            )}
          </div>
        ))}
      </div>
    </section>
  );
}
