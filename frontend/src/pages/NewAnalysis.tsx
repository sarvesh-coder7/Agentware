import React from 'react'
import { AnalysisWorkspace } from '../components/AnalysisWorkspace'

export const NewAnalysis: React.FC = () => {
  return (
    <div className="new-analysis-page">
      <div className="container">
        <section className="new-analysis-hero">
          <p className="eyebrow">Developer Workflow Engine</p>
          <h1 className="page-title">
            New Analysis
          </h1>
          <p className="page-description">
            Analyze your codebase using a GitHub repository, upload a project ZIP, or paste source code directly to get AI-powered insights into your software.
          </p>
        </section>

        <section className="new-analysis-content">
          <AnalysisWorkspace />
        </section>
      </div>
    </div>
  )
}
