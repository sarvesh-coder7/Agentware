import { useState, useRef } from 'react'
import { useNavigate } from 'react-router-dom'
import { GitBranch, Upload, Code, AlertCircle, CheckCircle } from 'lucide-react'
import { analyzeGitHub, analyzeUpload, analyzeCode } from '../services/api'
import { LoadingState } from './LoadingState'

const LANGUAGES = [
  'Python', 'JavaScript', 'TypeScript', 'Java', 'Go', 'Rust',
  'C', 'C++', 'PHP', 'Ruby', 'Swift', 'Kotlin',
  'HTML', 'CSS', 'SQL', 'JSON', 'YAML', 'Shell',
]

type Tab = 'github' | 'upload' | 'paste'

interface AnalysisWorkspaceProps {
  initialTab?: Tab
  embedded?: boolean
}

export const AnalysisWorkspace: React.FC<AnalysisWorkspaceProps> = ({
  initialTab = 'github',
  embedded = false,
}) => {
  const navigate = useNavigate()
  const [tab, setTab] = useState<Tab>(initialTab)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  // GitHub state
  const [ghUrl, setGhUrl] = useState('')
  const [ghBranch, setGhBranch] = useState('')

  // Upload state
  const [file, setFile] = useState<File | null>(null)
  const [uploadProgress, setUploadProgress] = useState(0)
  const [dragOver, setDragOver] = useState(false)
  const fileRef = useRef<HTMLInputElement>(null)

  // Code state
  const [code, setCode] = useState('')
  const [language, setLanguage] = useState('Python')
  const [filename, setFilename] = useState('main.py')

  const validateGithubUrl = (url: string): string | null => {
    if (!url.trim()) return 'Please enter a GitHub repository URL.'
    let parsed: URL
    try { parsed = new URL(url.trim()) } catch { return 'This is not a valid URL.' }
    if (!['github.com', 'www.github.com'].includes(parsed.hostname.toLowerCase())) {
      return 'Only GitHub repository URLs are supported (github.com).'
    }
    const parts = parsed.pathname.replace(/\.git$/, '').split('/').filter(Boolean)
    if (parts.length < 2) return 'Please include both owner and repository name: https://github.com/owner/repo'
    if (parts.length > 2 && parts[2].toLowerCase() !== 'tree') {
      return 'Issue links, PR links, and file links are not supported. Use: https://github.com/owner/repo'
    }
    return null
  }

  const handleGithub = async () => {
    const validationError = validateGithubUrl(ghUrl)
    if (validationError) { setError(validationError); return }
    setError('')
    setLoading(true)
    try {
      const result = await analyzeGitHub(ghUrl.trim(), ghBranch.trim() || undefined)
      navigate(`/analysis/${result.analysis_id}`)
    } catch (e: any) {
      const detail = e?.response?.data?.detail || 'Analysis failed. Check the URL and try again.'
      setError(detail)
      setLoading(false)
    }
  }

  const handleUpload = async () => {
    if (!file) { setError('Please select a ZIP file.'); return }
    setError('')
    setLoading(true)
    try {
      const result = await analyzeUpload(file, setUploadProgress)
      navigate(`/analysis/${result.analysis_id}`)
    } catch (e: any) {
      setError(e?.response?.data?.detail || 'Upload failed. Check the file and try again.')
      setLoading(false)
    }
  }

  const handleCode = async () => {
    if (!code.trim()) { setError('Please paste some code.'); return }
    setError('')
    setLoading(true)
    try {
      const result = await analyzeCode(code, language.toLowerCase(), filename || 'snippet')
      navigate(`/analysis/${result.analysis_id}`)
    } catch (e: any) {
      setError(e?.response?.data?.detail || 'Analysis failed. Try again.')
      setLoading(false)
    }
  }

  const onDrop = (e: React.DragEvent) => {
    e.preventDefault()
    setDragOver(false)
    const f = e.dataTransfer.files[0]
    if (f && f.name.endsWith('.zip')) { setFile(f); setError('') }
    else setError('Only ZIP files are supported.')
  }

  const onFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0]
    if (f) { setFile(f); setError('') }
  }

  if (loading) {
    return (
      <div style={{ padding: embedded ? '40px 0' : '80px 0' }}>
        <LoadingState source={tab} />
      </div>
    )
  }

  return (
    <div id="analysis-section" style={{ width: '100%' }}>
      {/* Tabs */}
      <div className="tabs analysis-tabs">
        <button
          type="button"
          className={`tab${tab === 'github' ? ' active' : ''}`}
          onClick={() => { setTab('github'); setError('') }}
        >
          <GitBranch size={14} className="tab-icon" />
          <span>GitHub Repository</span>
        </button>
        <button
          type="button"
          className={`tab${tab === 'upload' ? ' active' : ''}`}
          onClick={() => { setTab('upload'); setError('') }}
        >
          <Upload size={14} className="tab-icon" />
          <span>Upload ZIP</span>
        </button>
        <button
          type="button"
          className={`tab${tab === 'paste' ? ' active' : ''}`}
          onClick={() => { setTab('paste'); setError('') }}
        >
          <Code size={14} className="tab-icon" />
          <span>Paste Code</span>
        </button>
      </div>

      {error && (
        <div className="analysis-alert-error">
          <AlertCircle size={16} />
          <span>{error}</span>
        </div>
      )}

      {/* GitHub Tab */}
      {tab === 'github' && (
        <div className="tab-pane-content">
          <div className="card analysis-form-card">
            <div className="field">
              <label htmlFor="gh-url-input">GitHub Repository URL</label>
              <input
                id="gh-url-input"
                type="url"
                value={ghUrl}
                onChange={e => setGhUrl(e.target.value)}
                onKeyDown={e => e.key === 'Enter' && handleGithub()}
                placeholder="https://github.com/username/project-name"
                autoComplete="off"
                spellCheck={false}
              />
            </div>
            <div className="field">
              <label htmlFor="gh-branch-input">Branch (optional)</label>
              <input
                id="gh-branch-input"
                type="text"
                value={ghBranch}
                onChange={e => setGhBranch(e.target.value)}
                placeholder="main"
                autoComplete="off"
                spellCheck={false}
              />
            </div>
            <button
              type="button"
              className="btn btn-primary-action"
              onClick={handleGithub}
            >
              ANALYZE REPOSITORY ↗
            </button>
          </div>

          <div className="card card-gray analysis-info-card">
            <div className="info-header">
              <span className="info-bar"></span>
              <h4 className="info-title">PUBLIC &amp; PRIVATE REPOSITORIES</h4>
            </div>
            <p className="info-desc">
              Public repositories are analyzed via GitHub REST API without authentication.
              For private repositories, provide a GitHub personal access token with read-only permissions in your environment.
            </p>
            <div className="example-repo-row">
              <span className="example-label">Try an example:</span>
              <div className="example-buttons">
                <button
                  type="button"
                  className="example-repo-btn"
                  onClick={() => setGhUrl('https://github.com/octocat/Hello-World')}
                >
                  octocat/Hello-World
                </button>
                <button
                  type="button"
                  className="example-repo-btn"
                  onClick={() => setGhUrl('https://github.com/pallets/flask')}
                >
                  pallets/flask
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Upload Tab */}
      {tab === 'upload' && (
        <div className="tab-pane-content">
          <div className="card analysis-form-card">
            <div
              className={`upload-zone${dragOver ? ' drag-over' : ''}`}
              onDragOver={e => { e.preventDefault(); setDragOver(true) }}
              onDragLeave={() => setDragOver(false)}
              onDrop={onDrop}
              onClick={() => fileRef.current?.click()}
            >
              <Upload size={38} className="upload-icon" />
              {file ? (
                <div className="upload-file-details">
                  <CheckCircle size={22} className="upload-check-icon" />
                  <h3>{file.name}</h3>
                  <p>{(file.size / 1024 / 1024).toFixed(2)} MB</p>
                </div>
              ) : (
                <div className="upload-prompt">
                  <h3>Drop your project ZIP file here</h3>
                  <p>or click to browse files — max 50 MB archive</p>
                </div>
              )}
              <input ref={fileRef} type="file" accept=".zip" hidden onChange={onFileChange} />
            </div>
            {uploadProgress > 0 && uploadProgress < 100 && (
              <div className="progress-bar-wrap">
                <div className="progress-bar" style={{ width: `${uploadProgress}%` }} />
              </div>
            )}
            <button
              type="button"
              className="btn btn-primary-action"
              onClick={handleUpload}
              disabled={!file}
            >
              UPLOAD AND ANALYZE ↗
            </button>
          </div>
        </div>
      )}

      {/* Paste Code Tab */}
      {tab === 'paste' && (
        <div className="tab-pane-content">
          <div className="card analysis-form-card">
            <div className="grid grid-2 paste-meta-grid">
              <div className="field">
                <label htmlFor="language-select">Language</label>
                <select id="language-select" value={language} onChange={e => setLanguage(e.target.value)}>
                  {LANGUAGES.map(l => <option key={l}>{l}</option>)}
                </select>
              </div>
              <div className="field">
                <label htmlFor="filename-input">Filename</label>
                <input
                  id="filename-input"
                  type="text"
                  value={filename}
                  onChange={e => setFilename(e.target.value)}
                  placeholder="main.py"
                  spellCheck={false}
                />
              </div>
            </div>
            <div className="field">
              <label htmlFor="code-textarea">Source Code</label>
              <textarea
                id="code-textarea"
                value={code}
                onChange={e => setCode(e.target.value)}
                placeholder={`// Paste your ${language} source code here for static and AI review...`}
                className="code-editor-area"
                spellCheck={false}
              />
            </div>
            <button
              type="button"
              className="btn btn-primary-action"
              onClick={handleCode}
            >
              ANALYZE CODE ↗
            </button>
          </div>
        </div>
      )}
    </div>
  )
}
