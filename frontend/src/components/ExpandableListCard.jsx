import { classificationClass } from "../utils/analysis";

const classificationConfig = {
  green: {
    icon: "✓",
    label: "Bandera verde",
  },
  red: {
    icon: "!",
    label: "Bandera roja",
  },
  yellow: {
    icon: "–",
    label: "Información insuficiente",
  },
  neutral: {
    icon: "•",
    label: "Sin clasificación",
  },
};

export default function ExpandableListCard({
  title,
  subtitle,
  items,
  icon,
  sectionKey,
  expandedSections,
  toggleSection,
  getItemText,
  getQuestionByCode,
}) {
  const expanded = Boolean(expandedSections[sectionKey]);

  return (
    <div
      className={`flag-card expandable-list-card ${
        expanded ? "expanded" : ""
      }`}
    >
      <button
        type="button"
        className="expandable-card-toggle"
        onClick={() => toggleSection(sectionKey)}
        aria-expanded={expanded}
      >
        <div className="expandable-card-main">
          <div className="expandable-card-title">
            {icon && (
              <span
                className="expandable-card-icon"
                aria-hidden="true"
              >
                {icon}
              </span>
            )}

            <strong>{title}</strong>
          </div>

          <span
            className="expandable-card-chevron"
            aria-hidden="true"
          >
            {expanded ? "⌃" : "⌄"}
          </span>
        </div>

        <span className="expandable-card-subtitle">
          {subtitle}
        </span>
      </button>

      {expanded && (
        <div className="flag-detail-list">
          {items.length > 0 ? (
            items.map((item, index) => {
              const code =
                typeof item === "string"
                  ? item
                  : item?.codigo_pregunta;

              const question =
                getQuestionByCode?.(code) ||
                (typeof item === "object" ? item : null);

              const classification = question?.clasificacion
                ? classificationClass(question.clasificacion)
                : "neutral";

              const classificationInfo =
                classificationConfig[classification];

              return (
                <article
                  className="flag-detail-item"
                  key={`${sectionKey}-${code || item?.id || item?.slug || JSON.stringify(item)}`}
                >
                  <div className="flag-detail-header">
                    <span className="flag-detail-code">
                      {code || `Elemento ${index + 1}`}
                    </span>

                    <span
                      className={`flag-detail-classification ${classification}`}
                      title={classificationInfo.label}
                      aria-label={classificationInfo.label}
                    >
                      <span aria-hidden="true">
                        {classificationInfo.icon}
                      </span>

                      <span>
                        {classificationInfo.label}
                      </span>
                    </span>
                  </div>

                  {question?.pregunta && (
                    <div className="flag-detail-question">
                      <span>Pregunta</span>
                      <p>{question.pregunta}</p>
                    </div>
                  )}

                  {question?.evidencia && (
                    <div className="flag-detail-evidence">
                      <span>Evidencia</span>
                      <p>{question.evidencia}</p>
                    </div>
                  )}

                  {question?.justificacion && (
                    <div className="flag-detail-justification">
                      <span>Justificación</span>
                      <p>{question.justificacion}</p>
                    </div>
                  )}

                  {!question?.pregunta &&
                    !question?.evidencia &&
                    !question?.justificacion && (
                      <p className="empty-detail">
                        {getItemText(item)}
                      </p>
                    )}
                </article>
              );
            })
          ) : (
            <p className="empty-detail">
              No se identificaron elementos en esta categoría.
            </p>
          )}
        </div>
      )}
    </div>
  );
}