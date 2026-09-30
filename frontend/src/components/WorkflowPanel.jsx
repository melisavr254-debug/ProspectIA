const workflowSteps = [
  {
    id: 1,
    key: "record",
    title: "Grabación",
    description: "Captura de audio desde navegador",
  },
  {
    id: 2,
    key: "process",
    title: "Procesamiento",
    description: "Transcripción automática del audio",
  },
  {
    id: 3,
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
    <nav className="workflow-bar" aria-label="Progreso de la llamada">
      {workflowSteps.map((step, index) => {
        const isCompleted = index < displayIndex || isHistoryView;
        const isActive = !isHistoryView && step.key === currentStep;

        return (
          <div className="workflow-bar-step" key={step.id}>
            <span
              className={`workflow-bar-dot ${isActive ? "active" : ""} ${
                isCompleted ? "completed" : ""
              }`}
              title={step.description}
              aria-label={
                isCompleted ? `${step.title}: completado` : step.title
              }
            >
              {isCompleted ? "✓" : step.id}
            </span>

            <span className={`workflow-bar-label ${isActive ? "active" : ""}`}>
              {step.title}
            </span>

            {index < workflowSteps.length - 1 && (
              <span
                className={`workflow-bar-line ${isCompleted ? "completed" : ""}`}
                aria-hidden="true"
              />
            )}
          </div>
        );
      })}
    </nav>
  );
}
