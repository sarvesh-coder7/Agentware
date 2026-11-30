import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { listAnalyses, deleteAnalysis, downloadPdf } from '../services/api'
import { Analysis } from '../types'
import { Eye, Trash2, Download, GitBranch, Upload, Code, Plus } from 'lucide-react'

function sourceIcon(type: string) {
  if (type === 'github') return <GitBranch size={13} />
  if (type === 'upload') return <Upload size={13} />
  return <Code size={13} />
}

export const Reports: React.FC = () => {
  const [analyses, setAnalyses] = useState<Analysis[]>([])
  const [loading, setLoading] = useState(true)
  const [downloading, setDownloading] = useState<string | null>(null)
  const [error, setError] = useState('')

  const load = async () => {
    try {
      const data = await listAnalyses()
      setAnalyses(data)
    } catch {
      setError('Could not connect to backend. Make sure the server is running.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { load() }, [])

  const handleDelete = async (id: string) => {
    if (!confirm('Delete this analysis and its report?')) return
    await deleteAnalysis(id)
    setAnalyses(a => a.filter(x => x.id !== id))
  }

  const handleDownload = async (a: Analysis) => {
    setDownloading(a.id)
    try {
      await downloadPdf(a.id, a.project_name)
    } catch {
      alert('PDF generation failed.')
    } finally {
      setDownloading(null)
    }
  }

  return (
    <div className="container" style={{ padding: '48px 0 80px' }}>
      <div className="page-hero" style={{ padding: '0 0 40px' }}>
        <p className="eyebrow">History</p>
        <h1 className="page-title" style={{ fontSize: 'clamp(36px,5vw,64px)', letterSpacing: '-3px' }}>Reports</h1>
        <p className="page-description">All your previous analyses and exported reports.</p>
      </div>

      <div className="toolbar">
        <p className="muted" style={{ margin: 0, fontFamily: 'var(--font-mono)', fontSize: 11, letterSpacing: 1 }}>
          {analyses.length} ANALYSES
        </p>
        <Link to="/new-analysis" className="btn btn-sm">
          <Plus size={13} /> NEW ANALYSIS
        </Link>
      </div>

      {error && (
        <div className="card" style={{ marginBottom: 24 }}>
          <p style={{ color: '#555', margin: 0, fontSize: 13 }}>⚠ {error}</p>
        </div>
      )}

      {loading ? (
        <div className="empty-state">Loading reports...</div>
      ) : analyses.length === 0 ? (
        <div className="card card-gray" style={{ textAlign: 'center', padding: '64px 24px' }}>
          <p className="eyebrow" style={{ justifyContent: 'center' }}>Empty</p>
          <h3 style={{ fontFamily: 'var(--font-heading)', fontSize: 24, margin: '0 0 12px' }}>No analyses yet</h3>
          <p style={{ color: '#666', marginBottom: 24 }}>
            Start your first analysis to generate a report.
          </p>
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
                  <td style={{ fontWeight: 600, fontSize: 14 }}>{a.project_name}</td>
                  <td>
                    <span style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                      {sourceIcon(a.source_type)}
                      <span style={{ fontFamily: 'var(--font-mono)', fontSize: 10, textTransform: 'uppercase', letterSpacing: 1 }}>
                        {a.source_type}
                      </span>
                    </span>
                  </td>
                  <td style={{ fontFamily: 'var(--font-mono)', fontSize: 11, color: '#666', maxWidth: 240, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                    {a.repo_url || '—'}
                  </td>
                  <td style={{ fontFamily: 'var(--font-mono)', fontSize: 11, whiteSpace: 'nowrap' }}>
                    {new Date(a.created_at).toLocaleDateString()}
                  </td>
                  <td>
                    <span className={`badge badge-${a.status === 'complete' ? 'complete' : a.status === 'failed' ? 'failed' : 'pending'}`}>
                      {a.status}
                    </span>
                  </td>
                  <td>
                    <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                      {a.status === 'complete' && (
                        <>
                          <Link to={`/analysis/${a.id}`} className="btn btn-sm btn-outline" title="View report">
                            <Eye size={12} /> View
                          </Link>
                          <button
                            className="btn btn-sm"
                            onClick={() => handleDownload(a)}
                            disabled={downloading === a.id}
                            title="Download PDF"
                          >
                            <Download size={12} />
                            {downloading === a.id ? '...' : 'PDF'}
                          </button>
                        </>
                      )}
                      <button
                        className="btn btn-sm btn-outline"
                        onClick={() => handleDelete(a.id)}
                        title="Delete"
                        style={{ color: '#000' }}
                      >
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
