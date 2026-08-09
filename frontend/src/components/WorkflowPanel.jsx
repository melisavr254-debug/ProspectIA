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

export default function WorkflowPanel({
  currentStep,
  isHistoryView = false,
}) {
  const currentIndex = stepIndexes[currentStep] ?? -1;
  const displayIndex = isHistoryView
    ? workflowSteps.length - 1
    : currentIndex;

  return (
    <section className="workflow-card">
      <div className="workflow-header">
        <div className="workflow-eyebrow">
  Flujo ProspectIA
</div>

<h2>
  {isHistoryView ? "Consulta de llamada" : "Proceso de llamada"}
</h2>
      </div>

      <div className="workflow-progress">
        {workflowSteps.map((step, index) => (
          <div className="workflow-step-group" key={step.id}>
            <div
              className={`progress-step ${
  !isHistoryView && step.key === currentStep ? "active" : ""
} ${
  index < displayIndex || isHistoryView ? "completed" : ""
}`}
              title={step.description}
            >
              <span
  aria-label={
    index < displayIndex || isHistoryView
      ? "Completado"
      : `Paso ${step.id}`
  }
>
  {index < displayIndex || isHistoryView ? "✓" : step.id}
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
