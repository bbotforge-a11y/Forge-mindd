import React from "react";
import "@/App.css";
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import { AuthProvider, useAuth } from "@/lib/auth";
import Login from "@/pages/Login";
import Chat from "@/pages/Chat";
import Files from "@/pages/Files";
import Memory from "@/pages/Memory";
import Approvals from "@/pages/Approvals";
import Settings from "@/pages/Settings";

function Guarded({ children }) {
  const { chatId, ready } = useAuth();
  if (!ready) return null;
  if (!chatId) return <Navigate to="/forge-mind/login" replace />;
  return children;
}

function LoginRoute() {
  const { chatId, ready } = useAuth();
  if (!ready) return null;
  if (chatId) return <Navigate to="/forge-mind/chat" replace />;
  return <Login />;
}

function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<Navigate to="/forge-mind/chat" replace />} />
          <Route path="/forge-mind" element={<Navigate to="/forge-mind/chat" replace />} />
          <Route path="/forge-mind/login" element={<LoginRoute />} />
          <Route
            path="/forge-mind/chat"
            element={
              <Guarded>
                <Chat />
              </Guarded>
            }
          />
          <Route
            path="/forge-mind/files"
            element={
              <Guarded>
                <Files />
              </Guarded>
            }
          />
          <Route
            path="/forge-mind/memory"
            element={
              <Guarded>
                <Memory />
              </Guarded>
            }
          />
          <Route
            path="/forge-mind/approvals"
            element={
              <Guarded>
                <Approvals />
              </Guarded>
            }
          />
          <Route
            path="/forge-mind/settings"
            element={
              <Guarded>
                <Settings />
              </Guarded>
            }
          />
          <Route path="*" element={<Navigate to="/forge-mind/chat" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}

export default App;
