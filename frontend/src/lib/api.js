import axios from "axios";

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL || "";
export const API_BASE = `${BACKEND_URL}/api`;

const CHAT_ID_KEY = "forge_mind_chat_id";

export const getChatId = () => localStorage.getItem(CHAT_ID_KEY) || "";
export const setChatId = (id) => localStorage.setItem(CHAT_ID_KEY, id);
export const clearChatId = () => localStorage.removeItem(CHAT_ID_KEY);

const api = axios.create({ baseURL: API_BASE });

api.interceptors.request.use((config) => {
  const id = getChatId();
  if (id) {
    config.headers["X-Forge-Chat-Id"] = id;
  }
  return config;
});

export default api;

// ---------- Endpoints ----------

export const authLogin = (chat_id) =>
  api.post("/forge-mind/auth", { chat_id }).then((r) => r.data);

export const sendMessage = (payload) =>
  api.post("/forge-mind/message", payload).then((r) => r.data);

export const uploadFile = (file, chat_id, onProgress) => {
  const fd = new FormData();
  fd.append("file", file);
  fd.append("chat_id", chat_id);
  return api
    .post("/forge-mind/upload", fd, {
      headers: { "Content-Type": "multipart/form-data" },
      onUploadProgress: (e) => onProgress && onProgress(Math.round((e.loaded * 100) / (e.total || 1))),
    })
    .then((r) => r.data);
};

export const getHistory = (limit = 200) =>
  api.get(`/forge-mind/history?limit=${limit}`).then((r) => r.data);

export const listFiles = () => api.get("/forge-mind/files").then((r) => r.data);

export const fileDownloadUrl = (id) =>
  `${API_BASE}/forge-mind/files/${id}/download?chat_id=${encodeURIComponent(getChatId())}`;

export const listMemory = () => api.get("/forge-mind/memory").then((r) => r.data);

export const addMemory = (text) =>
  api.post("/forge-mind/memory", { text, chat_id: getChatId() }).then((r) => r.data);

export const deleteMemory = (id) =>
  api
    .delete(`/forge-mind/memory/${id}?chat_id=${encodeURIComponent(getChatId())}`)
    .then((r) => r.data);

export const listApprovals = (status) =>
  api
    .get(`/forge-mind/approvals${status ? `?status=${status}` : ""}`)
    .then((r) => r.data);

export const decideApproval = (id, decision) =>
  api
    .post(
      `/forge-mind/approvals/${id}/decide?decision=${decision}&chat_id=${encodeURIComponent(
        getChatId(),
      )}`,
    )
    .then((r) => r.data);

export const getSettings = () => api.get("/forge-mind/settings").then((r) => r.data);
export const patchSettings = (patch) =>
  api.patch("/forge-mind/settings", patch).then((r) => r.data);

export const getStats = () => api.get("/forge-mind/stats").then((r) => r.data);

export const ttsSynth = (text) =>
  api.post("/forge-mind/tts", { text, chat_id: getChatId() }).then((r) => r.data);

export const audioUrl = (path) => `${BACKEND_URL}${path}`;
