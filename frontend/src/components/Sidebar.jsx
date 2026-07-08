export default function Sidebar() {
  return (
    <aside className="sidebar">
      <div className="sidebar-brand">
        <div className="brand-icon">P</div>
        <div>
          <h2>ProspectIA</h2>
          <p>Automatización de llamadas</p>
        </div>
      </div>

      <nav className="sidebar-nav">
        <button className="nav-item">Dashboard</button>
        <button className="nav-item active">Nueva llamada</button>
        <button className="nav-item">Historial</button>
      </nav>

      <div className="sidebar-footer">
        <div className="setter-avatar">S</div>
        <div>
          <strong>Setter</strong>
          <p>Perfil del setter</p>
        </div>
      </div>
    </aside>
  );
}