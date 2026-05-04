import axios from "axios";
import { supabase } from "./supabase";

const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL || "/api",
});

// Attach Supabase auth token on every request
api.interceptors.request.use(async (config) => {
  const { data } = await supabase.auth.getSession();
  const token = data.session?.access_token;
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

export interface Job {
  id: string;
  filename: string;
  file_type: string;
  status: "pending" | "processing" | "done" | "error";
  pii_count: number;
  created_at: string;
  processed_at?: string;
  error_message?: string;
}

export const uploadFile = (file: File, onProgress?: (pct: number) => void) => {
  const form = new FormData();
  form.append("file", file);
  return api.post<Job>("/files/upload", form, {
    onUploadProgress: (e) => {
      if (onProgress && e.total) onProgress(Math.round((e.loaded * 100) / e.total));
    },
  });
};

export const uploadBatch = (files: File[], onProgress?: (pct: number) => void) => {
  const form = new FormData();
  files.forEach((f) => form.append("files", f));
  return api.post<{ jobs: Job[] }>("/files/batch", form, {
    onUploadProgress: (e) => {
      if (onProgress && e.total) onProgress(Math.round((e.loaded * 100) / e.total));
    },
  });
};

export const listJobs = () => api.get<Job[]>("/files");

export const getJob = (id: string) => api.get<Job>(`/files/${id}`);

export const getDownloadUrl = (id: string) =>
  api.get<{ download_url: string; filename: string }>(`/files/${id}/download`);

export const deleteJob = (id: string) => api.delete(`/files/${id}`);
