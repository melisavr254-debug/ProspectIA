import { useReducer } from "react";

const INITIAL_STATE = {
  showPasswordForm: false,
  showCurrentPassword: false,
  showNewPassword: false,
  showConfirmPassword: false,
  form: {
    current_password: "",
    new_password: "",
    confirm_password: "",
  },
  message: "",
  messageType: "info",
  saving: false,
};

function reducer(state, action) {
  switch (action.type) {
    case "togglePasswordForm":
      return { ...state, showPasswordForm: !state.showPasswordForm };
    case "toggleCurrentPassword":
      return { ...state, showCurrentPassword: !state.showCurrentPassword };
    case "toggleNewPassword":
      return { ...state, showNewPassword: !state.showNewPassword };
    case "toggleConfirmPassword":
      return { ...state, showConfirmPassword: !state.showConfirmPassword };
    case "setFormField":
      return { ...state, form: { ...state.form, [action.name]: action.value } };
    case "resetForm":
      return { ...state, form: INITIAL_STATE.form };
    case "setMessage":
      return { ...state, message: action.message, messageType: action.messageType || "info" };
    case "setSaving":
      return { ...state, saving: action.value };
    default:
      return state;
  }
}
import { API_URL } from "../config/api";
import { apiFetch, getRole, getToken, getUsername } from "../utils/auth";

export default function AccountSettings({ onManageUsers, onManageQualificationConfig }) {
  const username = getUsername();
  const role = getRole();
  const isAdmin = role === "admin";

  const [state, dispatch] = useReducer(reducer, INITIAL_STATE);

  const { showPasswordForm, showCurrentPassword, showNewPassword, showConfirmPassword, form, message, messageType, saving } = state;

  const handleChange = (event) => {
    const { name, value } = event.target;
    dispatch({ type: "setFormField", name, value });
  };

  const handlePasswordChange = async (event) => {
  event.preventDefault();

  dispatch({
    type: "setMessage",
    message: "",
    messageType: "info",
  });

    if (form.new_password !== form.confirm_password) {
      dispatch({
        type: "setMessage",
        message: "Las nuevas contraseñas no coinciden.",
        messageType: "danger",
      });
      return;
    }

    if (form.new_password.length < 12) {
      dispatch({
        type: "setMessage",
        message: "La nueva contraseña debe tener al menos 12 caracteres.",
        messageType: "danger",
      });
      return;
    }

    try {
      dispatch({ type: "setSaving", value: true });

      const response = await apiFetch(
        `${API_URL}/api/auth/password`,
        {
          method: "PATCH",
          headers: {
            "Content-Type": "application/json",
            Authorization: `Bearer ${getToken()}`,
          },
          body: JSON.stringify({
            current_password: form.current_password,
            new_password: form.new_password,
          }),
        }
      );

      const data = await response.json();

      if (!response.ok) {
        throw new Error(
          data?.detail ||
            "No se pudo actualizar la contraseña."
        );
      }

      dispatch({ type: "resetForm" });
      dispatch({ type: "togglePasswordForm" });
      dispatch({ type: "setMessage", message: "Contraseña actualizada correctamente.", messageType: "success" });
    } catch (error) {
      dispatch({ type: "setMessage", message: error?.message || "No se pudo actualizar la contraseña.", messageType: "danger" });
    } finally {
      dispatch({ type: "setSaving", value: false });
    }
  };

  return (
    <section className="settings-section">

      <div className="settings-section-header">
        <div>
          <span className="dashboard-eyebrow">
            CONFIGURACIÓN
          </span>

          <h1>Mi cuenta</h1>

          <p>
            Consulta tu cuenta y administra tu seguridad.
          </p>
        </div>
      </div>

      {message && (
        <div
          className={`settings-${messageType}`}
          role={messageType === "danger" ? "alert" : "status"}
          aria-live="polite"
        >
          {message}
        </div>
      )}

      <div className="account-card">

        <div className="account-card-header">
          <div className="account-avatar">
            {username.charAt(0).toUpperCase()}
          </div>

          <div className="account-identity">
            <span className="account-label">
              Usuario
            </span>

            <strong className="account-username">
              {username}
            </strong>
          </div>
        </div>

        <div className="account-details">

          <div className="account-detail">
            <span>Rol</span>
            <strong>
              {isAdmin ? "Administrador" : "Setter"}
            </strong>
          </div>

          <div className="account-detail">
            <span>Estado</span>

            <strong className="account-active">
              <span className="user-status-dot" />
              Activo
            </strong>
          </div>

        </div>

      </div>

      <div className="settings-subsection">

        <div className="settings-subsection-header">
          <div>
            <h2>Seguridad</h2>

            <p>
              Cambia tu contraseña para mantener segura
              tu cuenta.
            </p>
          </div>

          <button
            type="button"
            className="settings-primary-button"
            onClick={() =>
              dispatch({ type: "togglePasswordForm" })
            }
          >
            {showPasswordForm
              ? "Cancelar"
              : "Cambiar contraseña"}
          </button>
        </div>

        {showPasswordForm && (
          <form
            className="password-change-form"
            onSubmit={handlePasswordChange}
          >

            <div className="user-form-field">
              <label htmlFor="current_password">
                Contraseña actual
              </label>

              <div className="password-input-wrapper">
                <input
                    id="current_password"
                    name="current_password"
                    type={showCurrentPassword ? "text" : "password"}
                    value={form.current_password}
                    onChange={handleChange}
                    maxLength={128}
                    required
                    autoComplete="current-password"
                  />

                <button
                  type="button"
                  className="password-toggle"
                  onClick={() =>
                    dispatch({ type: "toggleCurrentPassword" })
                  }
                  aria-label={
                    showCurrentPassword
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
                    {showCurrentPassword ? (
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
              <label htmlFor="new_password">
                Nueva contraseña
              </label>

              <div className="password-input-wrapper">
                <input
                  id="new_password"
                  name="new_password"
                  type={showNewPassword ? "text" : "password"}
                  value={form.new_password}
                  onChange={handleChange}
                  minLength={12}
                  maxLength={128}
                  required
                  autoComplete="new-password"
                />

                <button
                  type="button"
                  className="password-toggle"
                  onClick={() =>
                    dispatch({ type: "toggleNewPassword" })
                  }
                  aria-label={
                    showNewPassword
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
                    {showNewPassword ? (
                      <>
                        <path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12Z" stroke="currentColor" strokeWidth="1.8"/>
                        <circle cx="12" cy="12" r="3" stroke="currentColor" strokeWidth="1.8"/>
                      </>
                    ) : (
                      <>
                        <path d="M3 3l18 18" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round"/>
                        <path d="M10.6 5.2A10.8 10.8 0 0 1 12 5c6.5 0 10 7 10 7a18.4 18.4 0 0 1-3.1 3.8M6.2 6.2C3.5 8.1 2 12 2 12s3.5 7 10 7c1.8 0 3.3-.5 4.6-1.2" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round"/>
                      </>
                    )}
                  </svg>
                </button>
            </div>
            </div>

            <div className="user-form-field">
              <label htmlFor="confirm_password">
                Confirmar nueva contraseña
              </label>

              <div className="password-input-wrapper">
                <input
                  id="confirm_password"
                  name="confirm_password"
                  type={showConfirmPassword ? "text" : "password"}
                  value={form.confirm_password}
                  onChange={handleChange}
                  minLength={12}
                  maxLength={128}
                  required
                  autoComplete="new-password"
                />

                <button
                  type="button"
                  className="password-toggle"
                  onClick={() =>
                    dispatch({ type: "toggleConfirmPassword" })
                  }
                  aria-label={
                    showConfirmPassword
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
                    {showConfirmPassword ? (
                      <>
                        <path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12Z" stroke="currentColor" strokeWidth="1.8"/>
                        <circle cx="12" cy="12" r="3" stroke="currentColor" strokeWidth="1.8"/>
                      </>
                    ) : (
                      <>
                        <path d="M3 3l18 18" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round"/>
                        <path d="M10.6 5.2A10.8 10.8 0 0 1 12 5c6.5 0 10 7 10 7a18.4 18.4 0 0 1-3.1 3.8M6.2 6.2C3.5 8.1 2 12 2 12s3.5 7 10 7c1.8 0 3.3-.5 4.6-1.2" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round"/>
                      </>
                    )}
                  </svg>
                </button>
              </div>
            </div>

            <p className="form-help">
              La contraseña debe tener al menos 12 caracteres.
            </p>

            <div className="user-form-actions">
              <button
                type="submit"
                className="settings-primary-button"
                disabled={saving}
              >
                {saving
                  ? "Guardando..."
                  : "Guardar contraseña"}
              </button>
            </div>

          </form>
        )}

      </div>

      {isAdmin && (
        <div className="settings-subsection">

          <div className="settings-subsection-header">

            <div>
              <span className="dashboard-eyebrow">
                ADMINISTRACIÓN
              </span>

              <h2>Usuarios</h2>

              <p>
                Administra las cuentas que tienen acceso
                a ProspectIA.
              </p>
            </div>

            <button
              type="button"
              className="settings-primary-button"
              onClick={onManageUsers}
            >
              Gestionar usuarios
            </button>

          </div>

          <div className="settings-subsection-header">

            <div>
              <h2>Rúbrica de calificación</h2>

              <p>
                Edita el prompt de análisis y la estructura de filtros,
                preguntas y diagnóstico sin necesidad de un deploy.
              </p>
            </div>

            <button
              type="button"
              className="settings-primary-button"
              onClick={onManageQualificationConfig}
            >
              Configurar rúbrica
            </button>

          </div>

        </div>
      )}

    </section>
  );
}
