const navItems = [
  { label: "Dashboard" },
  { label: "Nueva llamada", active: true },
  { label: "Historial" },
  { label: "Configuración" },
];

export default function Sidebar({ isOpen, onClose }) {
  return (
    <>
      <div
        className={`sidebar-overlay ${isOpen ? "show" : ""}`}
        onClick={onClose}
      ></div>

      <aside className={`sidebar ${isOpen ? "open" : ""}`}>
        <div className="sidebar-brand">
          <div className="brand-icon">P</div>

          <div>
            <h2>ProspectIA</h2>
            <p>Automatización de llamadas</p>
          </div>
        </div>

        <nav className="sidebar-nav">
          {navItems.map(({ label, active }) => (
            <button
              key={label}
              className={`nav-item ${active ? "active" : ""}`}
              type="button"
              onClick={onClose}
            >
              {label}
            </button>
          ))}
        </nav>

        <div className="sidebar-footer">
          <div className="setter-avatar">S</div>

          <div>
            <strong>Setter</strong>
            <p>Perfil del setter</p>
          </div>
        </div>
      </aside>
    </>
  );
}
