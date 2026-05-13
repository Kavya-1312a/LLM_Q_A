import axios from "axios";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

const api = axios.create({
  baseURL: API_BASE_URL,
});

export async function uploadFile({ file, userId }) {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("user_id", userId);

  const response = await api.post("/upload-file", formData, {
    headers: { "Content-Type": "multipart/form-data" },
  });

  return response.data;
}

export const uploadPdf = uploadFile;

export async function askQuestion({ documentId, question, userId }) {
  const formData = new FormData();
  formData.append("document_id", documentId);
  formData.append("question", question);
  formData.append("user_id", userId);

  const response = await api.post("/ask", formData, {
    headers: { "Content-Type": "multipart/form-data" },
  });

  return response.data;
}

export async function getDocuments(userId) {
  const response = await api.get("/documents", {
    params: { user_id: userId },
  });

  return response.data.documents ?? response.data ?? [];
}

export async function deleteDocument({ documentId, userId }) {
  const response = await api.delete(`/documents/${documentId}`, {
    params: { user_id: userId },
  });

  return response.data;
}
