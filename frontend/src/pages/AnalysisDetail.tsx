import { useEffect, useState, useRef } from 'react'
import { useParams, Link } from 'react-router-dom'
import { getAnalysis, sendChatMessage, downloadPdf } from '../services/api'
import { Analysis, ChatMessage } from '../types'
import { ReportView } from '../components/ReportView'
import { Download, Send, ArrowLeft, MessageSquare, Loader } from 'lucide-react'

function renderMarkdown(text: string): string {
  // Simple markdown renderer for chat messages
  return text
    .replace(/```(\w+)?\n([\s\S]*?)```/g, '<pre><code>$2</code></pre>')
    .replace(/`([^`]+)`/g, '<code>$1</code>')
    .replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
    .replace(/\*([^*]+)\*/g, '<em>$1</em>')
    .replace(/^### (.+)$/gm, '<h4 style="margin:12px 0 6px;font-family:var(--font-heading)">$1</h4>')
    .replace(/^## (.+)$/gm, '<h3 style="margin:16px 0 8px;font-family:var(--font-heading)">$1</h3>')
    .replace(/^# (.+)$/gm, '<h2 style="margin:20px 0 10px;font-family:var(--font-heading)">$1</h2>')
    .replace(/^\- (.+)$/gm, '<li style="margin:4px 0">$1</li>')
    .replace(/(<li[^>]*>.*<\/li>)/gs, '<ul style="padding-left:20px;margin:8px 0">$1</ul>')
    .replace(/\n\n/g, '<br/><br/>')
    .replace(/\n/g, '<br/>')
}

type UIMessage = ChatMessage & { isReport?: boolean; isPdfPrompt?: boolean }

export const AnalysisDetail: React.FC = () => {
  const { id } = useParams<{ id: string }>()
  const [analysis, setAnalysis] = useState<Analysis | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [messages, setMessages] = useState<UIMessage[]>([])
  const [input, setInput] = useState('')
  const [sending, setSending] = useState(false)
  const [downloading, setDownloading] = useState(false)
  const [showReport, setShowReport] = useState(false)
  const bottomRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!id) return
    const load = async () => {
      try {
        const data = await getAnalysis(id)
        setAnalysis(data)

        if (data.status === 'complete' && data.report) {
          const intro = `I've completed the analysis of **${data.project_name}**.

${data.report.executive_summary}

Here is your detailed report. You can scroll through it below, then ask me any follow-up questions about the codebase, architecture, or recommendations.`
          setMessages([
            { role: 'assistant', content: intro },
            { role: 'assistant', content: '__REPORT__', isReport: true },
            { role: 'assistant', content: '__PDF_PROMPT__', isPdfPrompt: true },
          ])
        } else if (data.status === 'failed') {
          setMessages([{
            role: 'assistant',
            content: `Analysis failed: ${data.error || 'Unknown error. Please try again.'}`,
          }])
        }
      } catch {
        setError('Could not load analysis. It may have been deleted.')
      } finally {
        setLoading(false)
      }
    }
    load()
  }, [id])

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  const handleSend = async () => {
    if (!input.trim() || sending || !analysis) return
    const userMsg = input.trim()
    setInput('')
    setMessages(m => [...m, { role: 'user', content: userMsg }])
    setSending(true)

    try {
      const history = messages
        .filter(m => !m.isReport && !m.isPdfPrompt)
        .map(m => ({ role: m.role, content: m.content }))

      const res = await sendChatMessage(id!, userMsg, history)
      setMessages(m => [...m, { role: 'assistant', content: res.message }])
    } catch (e: any) {
      setMessages(m => [...m, {
        role: 'assistant',
        content: `Sorry, I couldn't process that. ${e?.response?.data?.detail || 'Please try again.'}`,
      }])
    } finally {
      setSending(false)
    }
  }

  const handleDownload = async () => {
    if (!analysis) return
    setDownloading(true)
    try {
      await downloadPdf(analysis.id, analysis.project_name)
    } catch (err: any) {
      console.error('PDF download error:', err)
      alert(err?.message || 'PDF generation failed. Please try again.')
    } finally {
      setDownloading(false)
    }
  }

  if (loading) return (
    <div className="container" style={{ padding: '80px 0', textAlign: 'center' }}>
      <Loader size={32} style={{ animation: 'spin 1s linear infinite', display: 'block', margin: '0 auto 16px' }} />
      <p style={{ fontFamily: 'var(--font-mono)', fontSize: 12, letterSpacing: 1 }}>LOADING ANALYSIS...</p>
    </div>
  )

  if (error) return (
    <div className="container" style={{ padding: '80px 0', textAlign: 'center' }}>
      <p>{error}</p>
      <Link to="/reports" className="btn btn-outline" style={{ marginTop: 16 }}>← Back to Reports</Link>
    </div>
  )

  return (
    <div style={{ display: 'flex', flexDirection: 'column', height: 'calc(100vh - 82px)' }}>
      {/* Top bar */}
      <div style={{ borderBottom: '2px solid #000', background: '#fff', flexShrink: 0 }}>
        <div className="report-main-container" style={{ padding: '12px 0', display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 16 }}>
            <Link to="/reports" style={{ display: 'flex', alignItems: 'center', gap: 6, fontFamily: 'var(--font-mono)', fontSize: 11, letterSpacing: 1 }}>
              <ArrowLeft size={14} /> BACK
            </Link>
            <div style={{ width: 1, height: 20, background: '#000' }} />
            <div>
              <div style={{ fontFamily: 'var(--font-heading)', fontWeight: 700, fontSize: 15 }}>{analysis?.project_name}</div>
              <div style={{ fontFamily: 'var(--font-mono)', fontSize: 10, color: '#666', letterSpacing: 1, textTransform: 'uppercase' }}>
                {analysis?.source_type} · {analysis?.repo_url || 'local'}
              </div>
            </div>
          </div>
          <div style={{ display: 'flex', gap: 10 }}>
            <button className="btn btn-outline btn-sm" onClick={() => setShowReport(!showReport)}>
              {showReport ? 'HIDE REPORT' : 'VIEW REPORT'}
            </button>
            <button className="btn btn-sm" onClick={handleDownload} disabled={downloading}>
              <Download size={13} /> {downloading ? 'GENERATING...' : 'DOWNLOAD PDF'}
            </button>
          </div>
        </div>
      </div>

      {/* Full report panel (toggleable) */}
      {showReport && analysis?.report && (
        <div style={{ borderBottom: '2px solid #000', maxHeight: '50vh', overflow: 'auto', padding: '24px 0', background: '#fafafa', flexShrink: 0 }}>
          <div className="report-main-container">
            <ReportView report={analysis.report} onDownloadPdf={handleDownload} />
          </div>
        </div>
      )}

      {/* Chat messages / Main content container */}
      <div style={{ flex: 1, overflowY: 'auto', padding: '24px 0' }}>
        <div className="report-main-container">
        {messages.map((msg, i) => {
          if (msg.isReport && analysis?.report) {
            return (
              <div key={i} style={{ marginBottom: 20 }}>
                <div style={{ padding: '20px', border: '2px solid #000', background: '#fafafa' }}>
                  <ReportView report={analysis.report} onDownloadPdf={handleDownload} />
                </div>
              </div>
            )
          }
          if (msg.isPdfPrompt) {
            return (
              <div key={i} style={{ marginBottom: 20 }}>
                <div style={{ display: 'flex', gap: 12 }}>
                  <div style={{ width: 36, minWidth: 36, height: 36, border: '2px solid #000', background: '#000', color: '#fff', display: 'flex', alignItems: 'center', justifyContent: 'center', fontFamily: 'var(--font-mono)', fontSize: 11 }}>AI</div>
                  <div style={{ padding: '16px', border: '2px solid #000', background: '#fff', maxWidth: '80%' }}>
                    <p style={{ margin: '0 0 16px', fontSize: 14 }}>Would you like a PDF copy of this analysis report?</p>
                    <div style={{ display: 'flex', gap: 10 }}>
                      <button className="btn btn-sm" onClick={handleDownload} disabled={downloading}>
                        <Download size={12} /> DOWNLOAD PDF
                      </button>
                      <button className="btn btn-sm btn-outline" onClick={() => {
                        setInput('What are the most critical issues I should fix first?')
                      }}>
                        <MessageSquare size={12} /> CONTINUE CHAT
                      </button>
                    </div>
                  </div>
                </div>
              </div>
            )
          }

          const isUser = msg.role === 'user'
          return (
            <div key={i} className={`chat-message${isUser ? ' user' : ''}`} style={{ marginBottom: 20 }}>
              {!isUser && (
                <div className="chat-avatar">AI</div>
              )}
              <div
                className={`chat-bubble ${isUser ? 'user' : 'assistant'}`}
                dangerouslySetInnerHTML={{ __html: renderMarkdown(msg.content) }}
              />
              {isUser && (
                <div className="chat-avatar user-avatar">YOU</div>
              )}
            </div>
          )
        })}

        {sending && (
          <div className="chat-message" style={{ marginBottom: 20 }}>
            <div className="chat-avatar">AI</div>
            <div className="chat-bubble assistant" style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
              <Loader size={14} style={{ animation: 'spin 1s linear infinite' }} />
              <span style={{ fontFamily: 'var(--font-mono)', fontSize: 12 }}>Zyro is analyzing...</span>
            </div>
          </div>
        )}

        <div ref={bottomRef} />
        </div>
      </div>

      {/* Input area */}
      <div className="chat-input-area" style={{ flexShrink: 0 }}>
        <div className="report-main-container" style={{ display: 'flex', gap: 10, width: '100%', margin: '0 auto' }}>
          <input
            value={input}
            onChange={e => setInput(e.target.value)}
            onKeyDown={e => e.key === 'Enter' && !e.shiftKey && handleSend()}
            placeholder="Ask a question about this codebase..."
            disabled={sending || analysis?.status !== 'complete'}
          />
          <button className="btn" onClick={handleSend} disabled={sending || !input.trim() || analysis?.status !== 'complete'}>
            <Send size={16} />
          </button>
        </div>
      </div>

      <style>{`
        @keyframes spin { from { transform: rotate(0deg) } to { transform: rotate(360deg) } }
      `}</style>
    </div>
  )
}
