import axios from 'axios';
import type { Analysis, ChatMessage, AnalysisStartResponse } from '../types';

const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000/api';

const api = axios.create({ baseURL: API_BASE });

export const analyzeGitHub = async (url: string, branch?: string): Promise<AnalysisStartResponse> => {
  const { data } = await api.post('/analyze/github', { url, branch });
  return data;
};

export const analyzeUpload = async (file: File, onProgress?: (p: number) => void): Promise<AnalysisStartResponse> => {
  const form = new FormData();
  form.append('file', file);
  const { data } = await api.post('/analyze/upload', form, {
    onUploadProgress: (e) =>
      onProgress && onProgress(Math.round((e.loaded * 100) / (e.total || 1))),
  });
  return data;
};

export const analyzeCode = async (
  code: string,
  language: string,
  filename: string
): Promise<AnalysisStartResponse> => {
  const { data } = await api.post('/analyze/code', { code, language, filename });
  return data;
};

export const getAnalysis = async (id: string): Promise<Analysis> => {
  const { data } = await api.get(`/analyses/${id}`);
  return data;
};

export const listAnalyses = async (): Promise<Analysis[]> => {
  const { data } = await api.get('/analyses');
  return data;
};

export const deleteAnalysis = async (id: string): Promise<void> => {
  await api.delete(`/analyses/${id}`);
};

export const sendChatMessage = async (
  analysisId: string,
  message: string,
  history: ChatMessage[]
): Promise<{ message: string; sources?: string[] }> => {
  const { data } = await api.post('/chat', { analysis_id: analysisId, message, history });
  return data;
};

export const downloadPdf = async (analysisId: string, projectName: string): Promise<void> => {
  const response = await api.post(`/analyses/${analysisId}/pdf`, {}, { responseType: 'blob' });
  
  // If the server returned an error as JSON blob, handle it
  if (response.data.type === 'application/json') {
    const errorText = await response.data.text();
    let detail = 'PDF generation failed.';
    try {
      const errObj = JSON.parse(errorText);
      detail = errObj.detail || detail;
    } catch {
      detail = errorText || detail;
    }
    throw new Error(detail);
  }

  const blob = new Blob([response.data], { type: 'application/pdf' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  const safeName = projectName.replace(/[^A-Za-z0-9._-]+/g, '-').toLowerCase() || 'report';
  a.download = `zyro-report-${safeName}.pdf`;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
};

export const checkHealth = async (): Promise<boolean> => {
  try {
    await api.get('/health');
    return true;
  } catch {
    return false;
  }
};
