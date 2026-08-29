import { Routes, Route, Navigate } from "react-router-dom";
import App from "../App.jsx";

function AppRouter() {
  return (
    <Routes>
      <Route path="/panel" element={<App />} />
      <Route path="/new-call" element={<App />} />
      <Route path="/history" element={<App />} />
      <Route path="/history/:callId" element={<App />} />
      <Route path="/settings" element={<App />} />
      <Route path="/admin-users" element={<App />} />

      <Route path="/" element={<Navigate to="/panel" replace />} />

      <Route path="*" element={<Navigate to="/panel" replace />} />
    </Routes>
  );
}

export default AppRouter;