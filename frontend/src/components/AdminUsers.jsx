import { useEffect, useRef, useState } from "react";
import { API_URL } from "../config/api";
import { getToken } from "../utils/auth";

const roleLabels = {
  admin: "Administrador",
  setter: "Setter",
};

const CREATION_DATE_FORMATTER = new Intl.DateTimeFormat("es-MX", {
  day: "2-digit",
  month: "short",
  year: "numeric",
});

const formatCreationDate = (value) => {
  const date = new Date(value);

  if (Number.isNaN(date.getTime())) {
    return "—";
  }

  return CREATION_DATE_FORMATTER.format(date);
};

export default function AdminUsers({ onBack }) {
  const [users, setUsers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [showCreateForm, setShowCreateForm] = useState(false);
  const createInProgressRef = useRef(false);
  const [isCreating, setIsCreating] = useState(false);

  const [form, setForm] = useState({
    username: "",
    password: "",
    role: "setter",
  });

  const loadUsers = async (signal) => {
    try {
      setLoading(true);
      setError("");

      const response = await fetch(
        `${API_URL}/api/admin/users`,
        {
          signal,
          headers: {
            Authorization: `Bearer ${getToken()}`,
          },
        }
      );

      if (!response.ok) {
        throw new Error(
          "No se pudieron cargar los usuarios."
        );
      }

      const data = await response.json();

      setUsers(Array.isArray(data) ? data : []);
    } catch (err) {
      if (err?.name === "AbortError") return;
      setError(
        err?.message ||
          "No se pudieron cargar los usuarios."
      );
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      void loadUsers(controller.signal);
    }, 0);

    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, []);

  const handleChange = (event) => {
    const { name, value } = event.target;

    setForm((current) => ({
      ...current,
      [name]: value,
    }));
  };

  const handleCreate = async (event) => {
    event.preventDefault();

    setError("");

    if (createInProgressRef.current) return;
    createInProgressRef.current = true;
    setIsCreating(true);

    try {
      const response = await fetch(
        `${API_URL}/api/admin/users`,
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            Authorization: `Bearer ${getToken()}`,
          },
          body: JSON.stringify(form),
        }
      );

      const data = await response.json();

      if (!response.ok) {
        throw new Error(
          data?.detail ||
            "No se pudo crear el usuario."
        );
      }

      setForm({
        username: "",
        password: "",
        role: "setter",
      });

      setShowCreateForm(false);

      await loadUsers();
    } catch (err) {
      setError(
        err?.message ||
          "No se pudo crear el usuario."
      );
    }
    finally {
      createInProgressRef.current = false;
      setIsCreating(false);
    }
  };

  return (
  <section className="settings-section">
    <button
      type="button"
      className="back-to-history-btn"
      onClick={onBack}
    >
      Volver a configuración
    </button>

    <div className="settings-section-header">
      <div>
        <span className="dashboard-eyebrow">
          ADMINISTRACIÓN
        </span>

          <h2>Usuarios</h2>

          <p>
            Gestiona las cuentas que pueden acceder a
            ProspectIA y sus permisos.
          </p>
        </div>

        <button
          type="button"
          className="settings-primary-button"
          onClick={() =>
            setShowCreateForm((value) => !value)
          }
        >
          {showCreateForm
            ? "Cancelar"
            : "+ Crear usuario"}
        </button>
      </div>

      {error && (
        <div className="settings-error">
          {error}
        </div>
      )}

      {showCreateForm && (
        <form
          className="user-create-form"
          onSubmit={handleCreate}
        >
          <div className="user-form-field">
            <label htmlFor="username">
              Usuario
            </label>

            <input
              id="username"
              name="username"
              type="text"
              value={form.username}
              onChange={handleChange}
              minLength={3}
              maxLength={50}
              required
              placeholder="Ej. setter2"
            />
          </div>

          <div className="user-form-field">
            <label htmlFor="password">
              Contraseña
            </label>

            <input
              id="password"
              name="password"
              type="password"
              value={form.password}
              onChange={handleChange}
              minLength={12}
              maxLength={128}
              required
              placeholder="Mínimo 12 caracteres"
            />
          </div>

          <div className="user-form-field">
            <label htmlFor="role">
              Rol
            </label>

            <select
              id="role"
              name="role"
              value={form.role}
              onChange={handleChange}
            >
              <option value="setter">
                Setter
              </option>

              <option value="admin">
                Administrador
              </option>
            </select>
          </div>

          <div className="user-form-actions">
            <button
              type="submit"
              className="settings-primary-button"
              disabled={isCreating}
            >
              {isCreating ? "Creando…" : "Crear usuario"}
            </button>
          </div>
        </form>
      )}

      <div className="users-table">
        <div className="users-table-header">
          <span>Usuario</span>
          <span>Rol</span>
          <span>Estado</span>
          <span>Alta</span>
        </div>

        {loading && (
          <div className="users-table-state">
            Cargando usuarios...
          </div>
        )}

        {!loading && !error && users.length === 0 && (
          <div className="users-table-state">
            No hay usuarios registrados.
          </div>
        )}

        {!loading && !error && users.map((user) => (
          <div className="users-table-row" key={user.id}>
            <div className="user-name-cell">
              <span className="user-avatar" aria-hidden="true">
                {user.username.charAt(0).toUpperCase()}
              </span>
              <strong>{user.username}</strong>
            </div>

            <span className="user-role">
              {roleLabels[user.role] || user.role}
            </span>

            <span
              className={`user-status ${user.is_active ? "active" : "inactive"}`}
            >
              <span className="user-status-dot" />
              {user.is_active ? "Activo" : "Inactivo"}
            </span>

            <span className="user-created">
              {formatCreationDate(user.created_at)}
            </span>
          </div>
        ))}
      </div>
    </section>
  );
}
