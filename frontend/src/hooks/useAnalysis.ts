import { useState, useCallback, useRef } from 'react';
import { Analysis, ChatMessage } from '../types';
import {
  analyzeGitHub,
  analyzeUpload,
  analyzeCode,
  getAnalysis,
  sendChatMessage as apiSendChat,
} from '../services/api';

export function useAnalysis() {
  const [analysis, setAnalysis] = useState<Analysis | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const stopPolling = () => {
    if (pollRef.current) {
      clearInterval(pollRef.current);
      pollRef.current = null;
    }
  };

  const pollAnalysis = useCallback((id: string) => {
    stopPolling();
    pollRef.current = setInterval(async () => {
      try {
        const a = await getAnalysis(id);
        setAnalysis(a);
        if (a.status === 'complete' || a.status === 'failed') {
          stopPolling();
          setLoading(false);
          if (a.status === 'failed') setError(a.error || 'Analysis failed');
        }
      } catch {
        stopPolling();
        setLoading(false);
        setError('Failed to fetch analysis status');
      }
    }, 2000);
  }, []);

  const startGitHub = useCallback(
    async (url: string, branch?: string) => {
      setLoading(true);
      setError(null);
      try {
        const res = await analyzeGitHub(url, branch);
        const a = await getAnalysis(res.analysis_id);
        setAnalysis(a);
        if (a.status !== 'complete' && a.status !== 'failed') pollAnalysis(res.analysis_id);
        else setLoading(false);
        return a;
      } catch (e: unknown) {
        const msg = (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail || 'Failed to start analysis';
        setError(msg);
        setLoading(false);
        return null;
      }
    },
    [pollAnalysis]
  );

  const startUpload = useCallback(
    async (file: File, onProgress?: (p: number) => void) => {
      setLoading(true);
      setError(null);
      try {
        const res = await analyzeUpload(file, onProgress);
        const a = await getAnalysis(res.analysis_id);
        setAnalysis(a);
        if (a.status !== 'complete' && a.status !== 'failed') pollAnalysis(res.analysis_id);
        else setLoading(false);
        return a;
      } catch (e: unknown) {
        const msg = (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail || 'Failed to start upload analysis';
        setError(msg);
        setLoading(false);
        return null;
      }
    },
    [pollAnalysis]
  );

  const startCode = useCallback(
    async (code: string, language: string, filename: string) => {
      setLoading(true);
      setError(null);
      try {
        const res = await analyzeCode(code, language, filename);
        const a = await getAnalysis(res.analysis_id);
        setAnalysis(a);
        if (a.status !== 'complete' && a.status !== 'failed') pollAnalysis(res.analysis_id);
        else setLoading(false);
        return a;
      } catch (e: unknown) {
        const msg = (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail || 'Failed to start code analysis';
        setError(msg);
        setLoading(false);
        return null;
      }
    },
    [pollAnalysis]
  );

  const loadAnalysis = useCallback(async (id: string) => {
    setLoading(true);
    setError(null);
    try {
      const a = await getAnalysis(id);
      setAnalysis(a);
      if (a.status !== 'complete' && a.status !== 'failed') pollAnalysis(id);
      else setLoading(false);
    } catch {
      setError('Analysis not found');
      setLoading(false);
    }
  }, [pollAnalysis]);

  const sendChat = useCallback(
    async (message: string, history: ChatMessage[]): Promise<string> => {
      if (!analysis) throw new Error('No analysis loaded');
      const res = await apiSendChat(analysis.id, message, history);
      return res.message;
    },
    [analysis]
  );

  return {
    analysis,
    loading,
    error,
    startGitHub,
    startUpload,
    startCode,
    loadAnalysis,
    sendChat,
    stopPolling,
  };
}
