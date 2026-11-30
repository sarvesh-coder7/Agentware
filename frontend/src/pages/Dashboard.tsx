import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { listAnalyses, deleteAnalysis } from '../services/api'
import { Analysis } from '../types'
import { Plus, Trash2, Eye, GitBranch, Upload, Code } from 'lucide-react'

function sourceIcon(type: string) {
  if (type === 'github') return <GitBranch size={14} />
  if (type === 'upload') return <Upload size={14} />
  return <Code size={14} />
}

function statusClass(status: string) {
  if (status === 'complete') return 'badge badge-complete'
  if (status === 'failed') return 'badge badge-failed'
  return 'badge badge-pending'
}

export const Dashboard: React.FC = () => {
  const [analyses, setAnalyses] = useState<Analysis[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const load = async () => {
    try {
      const data = await listAnalyses()
      setAnalyses(data)
    } catch {
      setError('Could not connect to backend. Make sure the backend server is running on port 8000.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { load() }, [])

  const handleDelete = async (id: string) => {
    if (!confirm('Delete this analysis?')) return
    await deleteAnalysis(id)
    setAnalyses(a => a.filter(x => x.id !== id))
  }

  const stats = {
    total: analyses.length,
    github: analyses.filter(a => a.source_type === 'github').length,
    files: analyses.filter(a => a.source_type === 'upload').length,
    reports: analyses.filter(a => a.status === 'complete').length,
  }

  return (
    <div className="container" style={{ padding: '48px 0' }}>
      <div className="page-hero" style={{ padding: '0 0 40px' }}>
        <p className="eyebrow">Overview</p>
        <h1 className="page-title" style={{ fontSize: 'clamp(36px,5vw,64px)', letterSpacing: '-3px' }}>Dashboard</h1>
        <p className="page-description">Your analysis history and platform overview.</p>
      </div>

      {/* Stats */}
      <div className="grid grid-4" style={{ marginBottom: 40 }}>
        <div className="card">
          <span className="card-label">Total Analyses</span>
          <span className="stat-number">{stats.total}</span>
        </div>
        <div className="card">
          <span className="card-label">GitHub Repos</span>
          <span className="stat-number">{stats.github}</span>
        </div>
        <div className="card">
          <span className="card-label">ZIP Uploads</span>
          <span className="stat-number">{stats.files}</span>
        </div>
        <div className="card">
          <span className="card-label">Reports Ready</span>
          <span className="stat-number">{stats.reports}</span>
        </div>
      </div>

      {/* Recent analyses */}
      <div className="section-heading">
        <div>
          <p className="eyebrow">History</p>
          <h2>Recent Analyses</h2>
        </div>
        <Link to="/new-analysis" className="btn btn-sm">
          <Plus size={14} /> NEW ANALYSIS
        </Link>
      </div>

      {error && (
        <div className="card" style={{ borderColor: '#000', marginBottom: 24 }}>
          <p style={{ color: '#555', margin: 0 }}>⚠ {error}</p>
        </div>
      )}

      {loading ? (
        <div className="empty-state">Loading analyses...</div>
      ) : analyses.length === 0 ? (
        <div className="card card-gray" style={{ textAlign: 'center', padding: '48px 24px' }}>
          <p className="eyebrow" style={{ justifyContent: 'center' }}>No analyses yet</p>
          <h3 style={{ fontFamily: 'var(--font-heading)', fontSize: 24, margin: '0 0 12px' }}>Start your first analysis</h3>
          <p style={{ color: '#666', marginBottom: 24 }}>Submit a GitHub URL, upload a ZIP, or paste code to get started.</p>
          <Link to="/new-analysis" className="btn">START ANALYSIS ↗</Link>
        </div>
      ) : (
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Project</th>
                <th>Source</th>
                <th>Repository / File</th>
                <th>Date</th>
                <th>Status</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {analyses.map(a => (
                <tr key={a.id}>
                  <td style={{ fontWeight: 600 }}>{a.project_name}</td>
                  <td>
                    <span style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                      {sourceIcon(a.source_type)}
                      <span style={{ fontFamily: 'var(--font-mono)', fontSize: 11, textTransform: 'uppercase' }}>
                        {a.source_type}
                      </span>
                    </span>
                  </td>
                  <td style={{ fontFamily: 'var(--font-mono)', fontSize: 11, color: '#666', maxWidth: 220, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                    {a.repo_url || '—'}
                  </td>
                  <td style={{ fontFamily: 'var(--font-mono)', fontSize: 11, whiteSpace: 'nowrap' }}>
                    {new Date(a.created_at).toLocaleDateString()}
                  </td>
                  <td><span className={statusClass(a.status)}>{a.status}</span></td>
                  <td>
                    <div style={{ display: 'flex', gap: 6 }}>
                      {a.status === 'complete' && (
                        <Link to={`/analysis/${a.id}`} className="btn btn-sm btn-outline">
                          <Eye size={12} /> View
                        </Link>
                      )}
                      <button className="btn btn-sm" style={{ background: '#fff', color: '#000', border: '2px solid #000' }}
                        onClick={() => handleDelete(a.id)}>
                        <Trash2 size={12} />
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
