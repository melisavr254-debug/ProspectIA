import { useState } from "react";
import { login } from "../utils/auth";

function Login({ onLogin }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");

  const handleSubmit = async (event) => {
    event.preventDefault();

    try {
      await login(username, password);

      onLogin();
    } catch {
      setError(
        "Usuario o contraseña incorrectos."
      );
    }
  };

  return (
    <div className="login-page">
      <div className="login-card">
        <div className="login-logo">
          P
        </div>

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
          <input
            type="text"
            placeholder="Usuario"
            value={username}
            onChange={(event) =>
              setUsername(event.target.value)
            }
          />

          <input
            type="password"
            placeholder="Contraseña"
            value={password}
            onChange={(event) =>
              setPassword(event.target.value)
            }
          />

          <button type="submit">
            Iniciar sesión
          </button>

          {error && (
            <div className="login-error">
              {error}
            </div>
          )}
        </form>
      </div>
    </div>
  );
}

export default Login;