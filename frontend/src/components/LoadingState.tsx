import React, { useEffect, useState } from 'react';

const STEPS_BY_SOURCE: Record<string, string[]> = {
  github: [
    'Validating GitHub repository URL...',
    'Cloning repository (deep inspection)...',
    'Scanning files recursively...',
    'Detecting languages, dependencies & secrets...',
    'Running AI analysis (Astra → Gemini → Groq)...',
    'Generating structured report...',
  ],
  upload: [
    'Extracting ZIP archive...',
    'Filtering source files...',
    'Running AI analysis...',
    'Generating report...',
  ],
  paste: [
    'Processing code snippet...',
    'Running AI analysis...',
    'Generating report...',
  ],
};

interface LoadingStateProps {
  source?: string;
  currentStep?: number;
  progress?: number;
  message?: string;
}

export const LoadingState: React.FC<LoadingStateProps> = ({
  source = 'github',
  currentStep,
  progress,
  message,
}) => {
  const STEPS = STEPS_BY_SOURCE[source] || STEPS_BY_SOURCE['github'];
  const [step, setStep] = useState(currentStep ?? 0);
  const [prog, setProg] = useState(progress ?? 0);

  useEffect(() => {
    if (progress !== undefined) { setProg(progress); return; }
    const interval = setInterval(() => {
      setProg(p => p >= 90 ? p : p + Math.random() * 3 + 1);
    }, 800);
    return () => clearInterval(interval);
  }, [progress]);

  useEffect(() => {
    if (currentStep !== undefined) { setStep(currentStep); return; }
    const interval = setInterval(() => {
      setStep(s => s < STEPS.length - 1 ? s + 1 : s);
    }, 12000); // longer intervals for deep clone analysis
    return () => clearInterval(interval);
  }, [currentStep, STEPS.length]);

  return (
    <div className="progress-container" style={{ maxWidth: 480, margin: '0 auto', textAlign: 'center' }}>
      <div className="eyebrow" style={{ justifyContent: 'center' }}>Analysis In Progress</div>
      <h2 style={{ fontFamily: 'var(--font-heading)', fontSize: 28, fontWeight: 800, letterSpacing: -1, margin: '12px 0 8px' }}>
        {message || STEPS[step]}
      </h2>
      <p style={{ color: '#666', fontSize: 13, margin: '0 0 32px' }}>
        This may take a minute depending on repository size.
      </p>

      <div className="progress-bar-wrap" style={{ marginBottom: 32 }}>
        <div className="progress-bar" style={{ width: `${Math.min(prog, 95)}%` }} />
      </div>

      <ul style={{ listStyle: 'none', padding: 0, margin: '0 0 24px', textAlign: 'left' }}>
        {STEPS.map((s, i) => (
          <li key={s} style={{
            display: 'flex', alignItems: 'center', gap: 12, padding: '8px 0',
            borderBottom: i < STEPS.length - 1 ? '1px solid #e5e5e5' : 'none',
            fontFamily: 'var(--font-mono)', fontSize: 12,
            color: i < step ? '#000' : i === step ? '#000' : '#aaa',
            fontWeight: i === step ? 700 : 400,
          }}>
            <span style={{ width: 20, textAlign: 'center' }}>
              {i < step ? '✓' : i === step ? '→' : '○'}
            </span>
            {s}
          </li>
        ))}
      </ul>

      <p className="progress-step">STEP {step + 1} / {STEPS.length}</p>
    </div>
  );
};
