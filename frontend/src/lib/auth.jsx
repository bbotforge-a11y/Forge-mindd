import React, { createContext, useContext, useEffect, useState, useCallback } from "react";
import { authLogin, getChatId, setChatId, clearChatId } from "@/lib/api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [state, setState] = useState({
    chatId: "",
    adminName: "",
    ready: false,
    loading: false,
    error: "",
  });

  useEffect(() => {
    const id = getChatId();
    if (!id) {
      setState((s) => ({ ...s, ready: true }));
      return;
    }
    (async () => {
      try {
        const r = await authLogin(id);
        setState({ chatId: r.chat_id, adminName: r.admin_name, ready: true, loading: false, error: "" });
      } catch (e) {
        clearChatId();
        setState({ chatId: "", adminName: "", ready: true, loading: false, error: "" });
      }
    })();
  }, []);

  const login = useCallback(async (id) => {
    setState((s) => ({ ...s, loading: true, error: "" }));
    setChatId(id);
    try {
      const r = await authLogin(id);
      setState({ chatId: r.chat_id, adminName: r.admin_name, ready: true, loading: false, error: "" });
      return true;
    } catch (e) {
      clearChatId();
      setState((s) => ({ ...s, loading: false, error: "Chat ID não autorizado." }));
      return false;
    }
  }, []);

  const logout = useCallback(() => {
    clearChatId();
    setState({ chatId: "", adminName: "", ready: true, loading: false, error: "" });
  }, []);

  return (
    <AuthContext.Provider value={{ ...state, login, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export const useAuth = () => useContext(AuthContext);
