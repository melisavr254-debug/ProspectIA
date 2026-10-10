import { useState } from "react";
import { login } from "../utils/auth";
import { validateLoginForm } from "../utils/validation";

function Login({ onLogin }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [rememberMe, setRememberMe] = useState(false);
  const [error, setError] = useState("");

  const handleSubmit = async (event) => {
    event.preventDefault();
    const validation = validateLoginForm(username, password);
    if (validation.error) {
      setError(validation.error);
      return;
    }

    try {

      await login(validation.value,password,rememberMe);

      onLogin();
    } catch {
      setError(
        "Usuario o contraseña incorrectos."
      );
    }
  };

  return (
  <div className="login-page">
    <header className="login-header">
    </header>

    <div className="login-card">

        <h1>ProspectIA</h1>

        <span className="login-badge">
          INICIAR SESIÓN
        </span>

        <p>
          Automatiza el registro, la transcripción
          y el análisis inteligente de llamadas.
        </p>

        <form
          onSubmit={handleSubmit}
          className="login-form"
        >
          <label htmlFor="login-username" className="sr-only">
            Usuario
          </label>
          <input
            id="login-username"
            type="text"
            placeholder="Usuario"
            value={username}
            maxLength={50}
            autoComplete="username"
            required
            onChange={(event) =>
              setUsername(event.target.value)
            }
          />

          <div className="password-input-wrapper">
            <label htmlFor="login-password" className="sr-only">
              Contraseña
            </label>
            <input
              id="login-password"
              type={showPassword ? "text" : "password"}
              placeholder="Contraseña"
              value={password}
              maxLength={128}
              autoComplete="current-password"
              required
              onChange={(event) =>
                setPassword(event.target.value)
              }
            />

            <button
            type="button"
            className="password-toggle"
            onClick={() =>
              setShowPassword((current) => !current)
            }
            aria-label={
              showPassword
                ? "Ocultar contraseña"
                : "Mostrar contraseña"
            }
          >
            <svg
              viewBox="0 0 24 24"
              width="21"
              height="21"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
              aria-hidden="true"
            >
              {showPassword ? (
                <>
                  <path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12Z" />
                  <circle cx="12" cy="12" r="3" />
                </>
              ) : (
                <>
                  <path d="M3 3l18 18" />
                  <path d="M10.6 10.6a2 2 0 0 0 2.8 2.8" />
                  <path d="M9.9 5.2A10.8 10.8 0 0 1 12 5c6.5 0 10 7 10 7a17.2 17.2 0 0 1-3.1 4.1" />
                  <path d="M6.2 6.2C3.6 8.2 2 12 2 12s3.5 7 10 7a10.8 10.8 0 0 0 4.1-.8" />
                </>
              )}
            </svg>
          </button>
          </div>

          <label className="login-remember">
            <input
              type="checkbox"
              checked={rememberMe}
              onChange={(event) =>
                setRememberMe(event.target.checked)
              }
            />
            <span>Recordarme por 7 días</span>
          </label>

          <button type="submit">
            Iniciar sesión
          </button>

          {error && (
            <div className="login-error" role="alert">
              {error}
            </div>
          )}
        </form>
      </div>
    </div>
  );
}

export default Login;
