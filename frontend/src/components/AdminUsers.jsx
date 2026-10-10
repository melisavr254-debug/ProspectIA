import { useEffect, useRef, useState } from "react";
import { API_URL } from "../config/api";
import { apiFetch, getToken, getUsername } from "../utils/auth";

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

const getApiErrorMessage = (data, fallback) => {
  if (typeof data?.detail === "string") {
    return data.detail;
  }

  if (Array.isArray(data?.detail)) {
    return data.detail
      .map((item) => {
        if (typeof item === "string") {
          return item;
        }

        if (typeof item?.msg === "string") {
          return item.msg;
        }

        return null;
      })
      .filter(Boolean)
      .join(". ");
  }

  if (typeof data?.message === "string") {
    return data.message;
  }

  return fallback;
};

export default function AdminUsers({ onBack }) {
  const [users, setUsers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [showCreateForm, setShowCreateForm] = useState(false);
  const [showCreatePassword, setShowCreatePassword] = useState(false);

  const [resetUserId, setResetUserId] = useState(null);
  const [resetPassword, setResetPassword] = useState("");
  const [resetPasswordConfirm, setResetPasswordConfirm] = useState("");
  const [showResetPassword, setShowResetPassword] = useState(false);
  const [isResetting, setIsResetting] = useState(false);

  const [form, setForm] = useState({
    username: "",
    password: "",
    role: "setter",
  });

  const createInProgressRef = useRef(false);
  const [isCreating, setIsCreating] = useState(false);

  const loadUsers = async (signal) => {
    try {
      setLoading(true);
      setError("");

      const response = await apiFetch(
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
      const response = await apiFetch(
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
          getApiErrorMessage(
            data,
            "No se pudo crear el usuario."
          )
        );
      }

      setForm({
        username: "",
        password: "",
        role: "setter",
      });

      setShowCreateForm(false);
      setShowCreatePassword(false);

      await loadUsers();
    } catch (err) {
      setError(
        err?.message ||
          "No se pudo crear el usuario."
      );
    } finally {
      createInProgressRef.current = false;
      setIsCreating(false);
    }
  };

  const handleResetPassword = async (event, userId) => {
  event.preventDefault();

  setError("");

  if (resetPassword !== resetPasswordConfirm) {
    setError("Las nuevas contraseñas no coinciden.");
    return;
  }

  if (resetPassword.length < 12) {
    setError(
      "La nueva contraseña debe tener al menos 12 caracteres."
    );
    return;
  }

  if (isResetting) return;

  setIsResetting(true);

  try {
    const response = await apiFetch(
      `${API_URL}/api/admin/users/${userId}/password`,
      {
        method: "PATCH",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${getToken()}`,
        },
        body: JSON.stringify({
          password: resetPassword,
        }),
      }
    );

    const data = await response.json();

    if (!response.ok) {
      throw new Error(
        getApiErrorMessage(
          data,
          "No se pudo restablecer la contraseña."
        )
      );
    }

    setResetUserId(null);
    setResetPassword("");
    setResetPasswordConfirm("");
    setShowResetPassword(false);

    setError("");
  } catch (err) {
    setError(
      err?.message ||
        "No se pudo restablecer la contraseña."
    );
  } finally {
    setIsResetting(false);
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
          onClick={() => {
            setShowCreateForm((value) => !value);
          }}
        >
          {showCreateForm
            ? "Cancelar"
            : "+ Crear usuario"}
        </button>
      </div>

      {error && (
        <div className="settings-error" role="alert" aria-live="polite">
          {error}
        </div>
      )}

      {/* =========================
          CREAR USUARIO
          ========================= */}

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

            <div className="password-input-wrapper">
              <input
                id="password"
                name="password"
                type={
                  showCreatePassword
                    ? "text"
                    : "password"
                }
                value={form.password}
                onChange={handleChange}
                minLength={12}
                maxLength={128}
                required
                placeholder="Mínimo 12 caracteres"
                autoComplete="new-password"
              />

              <button
                type="button"
                className="password-toggle"
                onClick={() =>
                  setShowCreatePassword(
                    (current) => !current
                  )
                }
                aria-label={
                  showCreatePassword
                    ? "Ocultar contraseña"
                    : "Mostrar contraseña"
                }
              >
                <svg
                  width="20"
                  height="20"
                  viewBox="0 0 24 24"
                  fill="none"
                  xmlns="http://www.w3.org/2000/svg"
                >
                  {showCreatePassword ? (
                    <>
                      <path
                        d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12Z"
                        stroke="currentColor"
                        strokeWidth="1.8"
                        strokeLinecap="round"
                        strokeLinejoin="round"
                      />
                      <circle
                        cx="12"
                        cy="12"
                        r="3"
                        stroke="currentColor"
                        strokeWidth="1.8"
                      />
                    </>
                  ) : (
                    <>
                      <path
                        d="M3 3l18 18"
                        stroke="currentColor"
                        strokeWidth="1.8"
                        strokeLinecap="round"
                      />
                      <path
                        d="M10.6 5.2A10.8 10.8 0 0 1 12 5c6.5 0 10 7 10 7a18.4 18.4 0 0 1-3.1 3.8M6.2 6.2C3.5 8.1 2 12 2 12s3.5 7 10 7c1.8 0 3.3-.5 4.6-1.2"
                        stroke="currentColor"
                        strokeWidth="1.8"
                        strokeLinecap="round"
                        strokeLinejoin="round"
                      />
                    </>
                  )}
                </svg>
              </button>
            </div>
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
              {isCreating
                ? "Creando…"
                : "Crear usuario"}
            </button>
          </div>
        </form>
      )}

      {/* =========================
          TABLA DE USUARIOS
          ========================= */}

      <div className="users-table">

        <div className="users-table-header">
          <span>Usuario</span>
          <span>Rol</span>
          <span>Estado</span>
          <span>Alta</span>
          <span>Acciones</span>
        </div>

        {loading && (
          <div className="users-table-state">
            Cargando usuarios...
          </div>
        )}

        {!loading &&
          !error &&
          users.length === 0 && (
            <div className="users-table-state">
              No hay usuarios registrados.
            </div>
          )}

        {!loading && !error && users.map((user) => (
          <div key={user.id}>
      
          <div className="users-table-row" key={user.id}>
            <div className="user-name-cell">
              <span className="user-avatar" aria-hidden="true">
                {user.username.charAt(0).toUpperCase()}
              </span>

              <strong className="user-name-text">{user.username}</strong>
            </div>

            <span className="user-role">
              <span className="mobile-field-label">Rol: </span>
              {roleLabels[user.role] || user.role}
            </span>

            <span
              className={`user-status ${
                user.is_active ? "active" : "inactive"
              }`}
            >
              <span className="user-status-dot" />
              <span className="mobile-field-label">Estado: </span>
              {user.is_active ? "Activo" : "Inactivo"}
            </span>

            <span className="user-created">
              <span className="mobile-field-label">Alta: </span>
              {formatCreationDate(user.created_at)}
            </span>

            {user.username !== getUsername() ? (
              <button
                type="button"
                className="user-reset-button"
                onClick={() => {
                  setResetUserId(user.id);
                  setResetPassword("");
                  setResetPasswordConfirm("");
                  setShowResetPassword(false);
                  setError("");
                }}
              >
                Restablecer contraseña
              </button>
            ) : (
              <span className="user-current-label">
                Cuenta actual
              </span>
            )}
          </div>

          {resetUserId === user.id && (
            <form
              className="user-reset-form"
              onSubmit={(event) =>
                handleResetPassword(event, user.id)
              }
            >
              <div className="user-reset-title">
                Restablecer contraseña de{" "}
                <strong>{user.username}</strong>
              </div>

              <div className="user-reset-fields">
                <div className="user-form-field">
                  <label htmlFor={`reset-password-${user.id}`}>
                    Nueva contraseña
                  </label>

                  <div className="password-input-wrapper">
                    <input
                      id={`reset-password-${user.id}`}
                      type={showResetPassword ? "text" : "password"}
                      value={resetPassword}
                      onChange={(event) =>
                        setResetPassword(event.target.value)
                      }
                      minLength={12}
                      maxLength={128}
                      required
                      placeholder="Mínimo 12 caracteres"
                      autoComplete="new-password"
                    />

                    <button
                      type="button"
                      className="password-toggle"
                      onClick={() =>
                        setShowResetPassword(
                          (current) => !current
                        )
                      }
                      aria-label={
                        showResetPassword
                          ? "Ocultar contraseña"
                          : "Mostrar contraseña"
                      }
                    >
                      <svg
                        width="20"
                        height="20"
                        viewBox="0 0 24 24"
                        fill="none"
                        xmlns="http://www.w3.org/2000/svg"
                      >
                        {showResetPassword ? (
                          <>
                            <path
                              d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12Z"
                              stroke="currentColor"
                              strokeWidth="1.8"
                              strokeLinecap="round"
                              strokeLinejoin="round"
                            />
                            <circle
                              cx="12"
                              cy="12"
                              r="3"
                              stroke="currentColor"
                              strokeWidth="1.8"
                            />
                          </>
                        ) : (
                          <>
                            <path
                              d="M3 3l18 18"
                              stroke="currentColor"
                              strokeWidth="1.8"
                              strokeLinecap="round"
                            />
                            <path
                              d="M10.6 5.2A10.8 10.8 0 0 1 12 5c6.5 0 10 7 10 7a18.4 18.4 0 0 1-3.1 3.8M6.2 6.2C3.5 8.1 2 12 2 12s3.5 7 10 7c1.8 0 3.3-.5 4.6-1.2"
                              stroke="currentColor"
                              strokeWidth="1.8"
                              strokeLinecap="round"
                              strokeLinejoin="round"
                            />
                          </>
                        )}
                      </svg>
                    </button>
                  </div>
                </div>

                <div className="user-form-field">
                  <label htmlFor={`reset-password-confirm-${user.id}`}>
                    Confirmar contraseña
                  </label>

                  <input
                    id={`reset-password-confirm-${user.id}`}
                    type={showResetPassword ? "text" : "password"}
                    value={resetPasswordConfirm}
                    onChange={(event) =>
                      setResetPasswordConfirm(event.target.value)
                    }
                    minLength={12}
                    maxLength={128}
                    required
                    placeholder="Repite la contraseña"
                    autoComplete="new-password"
                  />
                </div>
              </div>

              <div className="user-form-actions">
                <button
                  type="button"
                  className="settings-secondary-button"
                  onClick={() => {
                    setResetUserId(null);
                    setResetPassword("");
                    setResetPasswordConfirm("");
                    setShowResetPassword(false);
                  }}
                  disabled={isResetting}
                >
                  Cancelar
                </button>

                <button
                  type="submit"
                  className="settings-primary-button"
                  disabled={isResetting}
                >
                  {isResetting
                    ? "Restableciendo…"
                    : "Restablecer contraseña"}
                </button>
              </div>
            </form>
          )}
        </div>
      ))}
      </div>
    </section>
  );
}