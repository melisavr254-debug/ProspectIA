import { useEffect } from "react";
import { useNavigate } from "react-router-dom";
import Login from "./Login";
import { isAuthenticated } from "../utils/auth";

// The actual /login URL, kept separate from App so the address bar always
// matches what's on screen — App used to swap in <Login> internally while
// staying on whatever protected path you were on (e.g. /panel), which is
// also what let the browser's back button land you on a URL that looked
// authenticated but wasn't.
export default function LoginRoute() {
  const navigate = useNavigate();

  useEffect(() => {
    if (isAuthenticated()) {
      navigate("/panel", { replace: true });
    }
  }, [navigate]);

  // Covers the same case on the very first render, before the effect
  // above runs — e.g. the back button landing here with a still-valid
  // session: skip straight to /panel instead of flashing the form.
  if (isAuthenticated()) {
    return null;
  }

  return (
    <Login
      onLogin={() => navigate("/panel", { replace: true })}
    />
  );
}
