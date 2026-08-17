const navItems = [
  { key: "panel", label: "Panel", icon: "home" },
  { key: "new-call", label: "Nueva llamada", icon: "plus" },
  { key: "history", label: "Historial", icon: "clock" },
  { key: "settings", label: "Configuración", icon: "settings" },
];

const SidebarIcon = ({ name }) => {
  switch (name) {
    case "home":
      return (
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" width="20" height="20">
          <path d="M3 11.5L12 3l9 8.5V21a1 1 0 0 1-1 1h-5V15H9v7H4a1 1 0 0 1-1-1v-9.5z" />
        </svg>
      );
    case "plus":
      return (
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" width="20" height="20">
          <path d="M12 5v14M5 12h14" />
        </svg>
      );
    case "clock":
      return (
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" width="20" height="20">
          <circle cx="12" cy="12" r="8" />
          <path d="M12 7v5l3 3" />
        </svg>
      );
    case "settings":
      return (
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" width="20" height="20">
          <circle cx="12" cy="12" r="3" />
          <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09a1.65 1.65 0 0 0-1-1.51 1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09a1.65 1.65 0 0 0 1.51-1 1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z" />
        </svg>
      );
    default:
      return null;
  }
};

export default function Sidebar({isOpen,collapsed,activeView,onNavigate,onClose,onToggleCollapse,onLogout,}) {
return (
    <>
      <button
        type="button"
        className={`sidebar-overlay ${isOpen ? "show" : ""}`}
        onClick={onClose}
        tabIndex={isOpen ? 0 : -1}
        aria-label="Cerrar menú lateral"
      />

      <aside className={`sidebar ${isOpen ? "open" : ""} ${collapsed ? "collapsed" : ""}`}>
        <div className="sidebar-brand">
          <div className="brand-icon">P</div>

          <div>
            <h2>ProspectIA</h2>
            <p>Automatización de llamadas</p>
          </div>
        </div>

        <nav className="sidebar-nav">
          {navItems.map(({ key, icon, label }) => (
            <button
              key={key}
              className={`nav-item ${activeView === key ? "active" : ""}`}
              type="button"
              onClick={() => {
                onNavigate?.(key);
                onClose();
              }}
              aria-label={label}
              title={label}
            >
              <span className="nav-item-icon">
                <SidebarIcon name={icon} />
              </span>
              <span className="nav-item-label">{label}</span>
            </button>
          ))}
        </nav>

        <div className="sidebar-footer">
          <div className="footer-left">
            <div className="setter-avatar">S</div>

            <div>
              <strong>Setter</strong>
              <p>Perfil del setter</p>
              <button
              type="button"
              className="logout-btn"
              onClick={onLogout}
            >
              Cerrar sesión
            </button>
            </div>
          </div>

          <button
            type="button"
            className="sidebar-collapse-btn"
            onClick={onToggleCollapse}
            aria-label={collapsed ? "Expandir barra lateral" : "Colapsar barra lateral"}
            title={collapsed ? "Expandir barra lateral" : "Colapsar barra lateral"}
          >
            {collapsed ? "»" : "«"}
          </button>
        </div>
      </aside>
    </>
  );
}
