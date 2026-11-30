import React from 'react'
import { AnalysisWorkspace } from '../components/AnalysisWorkspace'

export const Home: React.FC = () => {
  return (
    <div className="container" style={{ padding: '40px 0 80px' }}>
      <div className="page-hero" style={{ padding: '0 0 32px' }}>
        <p className="eyebrow">Developer Workflow Engine</p>
        <h1 className="page-title" style={{ fontSize: 'clamp(36px, 5.5vw, 68px)', letterSpacing: '-3px' }}>
          New Analysis
        </h1>
        <p className="page-description" style={{ maxWidth: 640 }}>
          Submit a GitHub repository URL, upload a project ZIP archive, or paste source code directly to begin an AI-powered code inspection.
        </p>
      </div>

      <div style={{ maxWidth: 960, margin: '0 auto' }}>
        <AnalysisWorkspace />
      </div>
    </div>
  )
}
