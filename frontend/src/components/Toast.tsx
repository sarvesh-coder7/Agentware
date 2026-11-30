import React, { useEffect, useState, createContext, useContext, useCallback } from 'react';

interface ToastItem {
  id: string;
  message: string;
  type: 'info' | 'success' | 'error';
}

interface ToastContextValue {
  addToast: (message: string, type?: ToastItem['type']) => void;
}

const ToastContext = createContext<ToastContextValue>({ addToast: () => {} });

export const useToast = () => useContext(ToastContext);

let _addToast: ToastContextValue['addToast'] = () => {};

export const ToastContainer: React.FC = () => {
  const [toasts, setToasts] = useState<ToastItem[]>([]);

  const addToast = useCallback((message: string, type: ToastItem['type'] = 'info') => {
    const id = `${Date.now()}-${Math.random()}`;
    setToasts(t => [...t, { id, message, type }]);
    setTimeout(() => setToasts(t => t.filter(x => x.id !== id)), 4500);
  }, []);

  useEffect(() => { _addToast = addToast; }, [addToast]);

  return (
    <ToastContext.Provider value={{ addToast }}>
      <div className="toast-container">
        {toasts.map(t => (
          <div
            key={t.id}
            className={`toast ${t.type}`}
            onClick={() => setToasts(ts => ts.filter(x => x.id !== t.id))}
            style={{ cursor: 'pointer' }}
          >
            {t.type === 'error' ? '⚠ ' : t.type === 'success' ? '✓ ' : 'ℹ '}
            {t.message}
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
};

export const toast = {
  info: (msg: string) => _addToast(msg, 'info'),
  success: (msg: string) => _addToast(msg, 'success'),
  error: (msg: string) => _addToast(msg, 'error'),
};
