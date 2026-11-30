import React from 'react'
import { AnalysisWorkspace } from '../components/AnalysisWorkspace'

export const Home: React.FC = () => {
  return (
    <div className="new-analysis-page">
      <div className="container">
        <section className="new-analysis-hero">
          <p className="eyebrow">Developer Workflow Engine</p>
          <h1 className="page-title">
            New Analysis
          </h1>
          <p className="page-description">
            Submit a GitHub repository URL, upload a project ZIP archive, or paste source code directly to begin an AI-powered code inspection.
          </p>
        </section>

        <section className="new-analysis-content">
          <AnalysisWorkspace />
        </section>
      </div>
    </div>
  )
}
