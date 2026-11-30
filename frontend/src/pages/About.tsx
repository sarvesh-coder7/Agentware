import { Link } from 'react-router-dom'
import { GitBranch, Shield, FileText, MessageSquare, Zap, Code2 } from 'lucide-react'

export const About: React.FC = () => {
  return (
    <div>
      {/* Hero */}
      <section className="page-hero">
        <div className="container">
          <p className="eyebrow">About Zyro</p>
          <h1 className="page-title">Your AI software engineering assistant.</h1>
          <p className="page-description">
            Zyro is an intelligent AI developer workflow platform that helps developers
            understand, inspect, analyze, and validate their software projects. Submit any
            codebase and get a comprehensive, honest analysis in minutes.
          </p>
        </div>
      </section>

      {/* Features */}
      <section className="section">
        <div className="container">
          <div className="section-heading">
            <div>
              <p className="eyebrow">Capabilities</p>
              <h2>What Zyro does</h2>
            </div>
          </div>
          <div className="grid grid-3">
            <div className="card">
              <GitBranch size={24} style={{ marginBottom: 16 }} />
              <span className="card-label">Repository Analysis</span>
              <h3>GitHub Integration</h3>
              <p>
                Submit any public GitHub repository URL. Zyro fetches the file tree,
                inspects source files, reads configuration files, and builds a full
                understanding of the project structure.
              </p>
            </div>
            <div className="card">
              <Code2 size={24} style={{ marginBottom: 16 }} />
              <span className="card-label">Code Review</span>
              <h3>AI-Powered Analysis</h3>
              <p>
                Static analysis and AI code review identify potential bugs, security
                vulnerabilities, poor practices, missing error handling, hardcoded secrets,
                and dependency concerns.
              </p>
            </div>
            <div className="card">
              <MessageSquare size={24} style={{ marginBottom: 16 }} />
              <span className="card-label">Conversational AI</span>
              <h3>Chat With Your Code</h3>
              <p>
                After the initial analysis, ask follow-up questions. Zyro maintains
                repository context throughout the conversation and grounds its answers in
                the actual source files it inspected.
              </p>
            </div>
            <div className="card">
              <Shield size={24} style={{ marginBottom: 16 }} />
              <span className="card-label">Security</span>
              <h3>Security Observations</h3>
              <p>
                Every analysis includes a dedicated security review covering authentication,
                input validation, secrets exposure, dependency vulnerabilities, and
                configuration weaknesses.
              </p>
            </div>
            <div className="card">
              <FileText size={24} style={{ marginBottom: 16 }} />
              <span className="card-label">Reports</span>
              <h3>PDF Export</h3>
              <p>
                Download professionally formatted PDF reports with executive summary,
                tech stack, findings, severity ratings, file references, and actionable
                recommendations.
              </p>
            </div>
            <div className="card">
              <Zap size={24} style={{ marginBottom: 16 }} />
              <span className="card-label">Multiple Sources</span>
              <h3>Any Codebase</h3>
              <p>
                Analyze GitHub repositories, ZIP archives, individual files, or pasted
                code snippets. Zyro adapts to any input format and programming language.
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* Tech stack */}
      <section className="section">
        <div className="container">
          <div className="section-heading">
            <div>
              <p className="eyebrow">Technology</p>
              <h2>Built with</h2>
            </div>
          </div>
          <div className="grid grid-2">
            <div className="card card-gray">
              <span className="card-label">Frontend</span>
              <ul style={{ margin: 0, paddingLeft: 20, lineHeight: 2, color: '#444', fontSize: 14 }}>
                <li>React + TypeScript</li>
                <li>Vite (bundler)</li>
                <li>React Router</li>
                <li>Lucide React (icons)</li>
                <li>Custom CREDORA-inspired design system</li>
              </ul>
            </div>
            <div className="card card-gray">
              <span className="card-label">Backend</span>
              <ul style={{ margin: 0, paddingLeft: 20, lineHeight: 2, color: '#444', fontSize: 14 }}>
                <li>Python + FastAPI</li>
                <li>Groq AI (openai/gpt-oss-120b, 131k context)</li>
                <li>ReportLab (PDF generation)</li>
                <li>GitHub REST API</li>
                <li>HTTPX + AsyncIO</li>
              </ul>
            </div>
          </div>
        </div>
      </section>

      {/* CTA */}
      <section className="section" style={{ borderTop: '2px solid #000', paddingTop: 64 }}>
        <div className="container" style={{ textAlign: 'center' }}>
          <p className="eyebrow" style={{ justifyContent: 'center' }}>Get started</p>
          <h2 style={{ fontFamily: 'var(--font-heading)', fontSize: 'clamp(28px,5vw,48px)', fontWeight: 800, letterSpacing: '-2px', margin: '0 0 20px' }}>
            Ready to analyze your project?
          </h2>
          <p style={{ color: '#555', marginBottom: 32, maxWidth: 400, marginInline: 'auto' }}>
            Submit a GitHub URL and get a full AI analysis report in under two minutes.
          </p>
          <Link to="/new-analysis" className="btn">Login ↗</Link>
        </div>
      </section>
    </div>
  )
}
