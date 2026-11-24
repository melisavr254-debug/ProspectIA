import { Routes, Route, Navigate } from "react-router-dom";
import App from "../App.jsx";
import LoginRoute from "../components/LoginRoute.jsx";

function AppRouter() {
  return (
    <Routes>
      <Route path="/login" element={<LoginRoute />} />
      <Route path="/panel" element={<App />} />
      <Route path="/new-call" element={<App />} />
      <Route path="/new-call/:callId" element={<App />} />
      <Route path="/history" element={<App />} />
      <Route path="/history/:callId" element={<App />} />
      <Route path="/settings" element={<App />} />
      <Route path="/admin-users" element={<App />} />
      <Route path="/qualification-config" element={<App />} />

      <Route path="/" element={<Navigate to="/panel" replace />} />

      <Route path="*" element={<Navigate to="/panel" replace />} />
    </Routes>
  );
}

export default AppRouter;