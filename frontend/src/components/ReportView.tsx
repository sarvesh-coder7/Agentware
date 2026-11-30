import React from 'react';
import { AnalysisReport } from '../types';
import { SeverityBadge } from './SeverityBadge';
import { FileDown, MessageSquare } from 'lucide-react';

interface ReportViewProps {
  report: AnalysisReport;
  onDownloadPdf?: () => void;
  onContinueChat?: () => void;
  inline?: boolean; // when shown inside chat bubble
}

export const ReportView: React.FC<ReportViewProps> = ({
  report,
  onDownloadPdf,
  onContinueChat,
  inline = false,
}) => {
  const severityOrder = ['Critical', 'High', 'Medium', 'Low'];
  const sortedFindings = [...(report.findings || [])].sort(
    (a, b) => severityOrder.indexOf(a.severity) - severityOrder.indexOf(b.severity)
  );

  return (
    <div className={`report-wrapper ${inline ? 'inline-report' : ''}`}>
      {!inline && (
        <div style={{ marginBottom: 24 }}>
          <div className="eyebrow">Analysis Complete</div>
          <h1 className="report-title">{report.project_name}</h1>
          <p className="report-subtitle">Zyro — Code Analysis Report</p>
        </div>
      )}

      {/* Score + Action bar */}
      <div style={{ display: 'flex', alignItems: 'center', gap: 24, flexWrap: 'wrap', padding: '16px 0', borderTop: '2px solid #000', borderBottom: '2px solid #000', marginBottom: 24 }}>
        <div>
          <div className="score-display">{report.code_quality_score}/10</div>
          <div className="score-label">Code Quality Score</div>
        </div>
        {(onDownloadPdf || onContinueChat) && (
          <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
            {onDownloadPdf && (
              <button className="btn" onClick={onDownloadPdf}>
                <FileDown size={16} /> DOWNLOAD PDF
              </button>
            )}
            {onContinueChat && (
              <button className="btn btn-outline" onClick={onContinueChat}>
                <MessageSquare size={16} /> CONTINUE CHAT
              </button>
            )}
          </div>
        )}
      </div>

      {/* Executive Summary */}
      <div className="report-section">
        <h3>Executive Summary</h3>
        <p style={{ color: '#333', lineHeight: 1.8 }}>{report.executive_summary}</p>
      </div>

      {/* Project Overview */}
      {report.project_overview && (
        <div className="report-section">
          <h3>Project Overview</h3>
          <p style={{ color: '#333', lineHeight: 1.8 }}>{report.project_overview}</p>
        </div>
      )}

      {/* Tech Stack */}
      {report.tech_stack && (
        <div className="report-section">
          <h3>Technology Stack</h3>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(180px, 1fr))', gap: 16 }}>
            {report.tech_stack.languages?.length > 0 && (
              <div>
                <div className="card-label">Languages</div>
                <div>{report.tech_stack.languages.map((l) => <span key={l} className="tag">{l}</span>)}</div>
              </div>
            )}
            {report.tech_stack.frameworks?.length > 0 && (
              <div>
                <div className="card-label">Frameworks</div>
                <div>{report.tech_stack.frameworks.map((f) => <span key={f} className="tag">{f}</span>)}</div>
              </div>
            )}
            {report.tech_stack.databases?.length > 0 && (
              <div>
                <div className="card-label">Databases</div>
                <div>{report.tech_stack.databases.map((d) => <span key={d} className="tag">{d}</span>)}</div>
              </div>
            )}
            {report.tech_stack.tools?.length > 0 && (
              <div>
                <div className="card-label">Tools</div>
                <div>{report.tech_stack.tools.map((t) => <span key={t} className="tag">{t}</span>)}</div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Architecture */}
      {report.architecture && (
        <div className="report-section">
          <h3>Architecture</h3>
          <p style={{ color: '#333', lineHeight: 1.8 }}>{report.architecture}</p>
        </div>
      )}

      {/* File Responsibilities */}
      {report.file_responsibilities?.length > 0 && (
        <div className="report-section">
          <h3>File Responsibilities</h3>
          <table className="files-table">
            <thead>
              <tr>
                <th>File</th>
                <th>Purpose</th>
              </tr>
            </thead>
            <tbody>
              {report.file_responsibilities.map((f, i) => (
                <tr key={i}>
                  <td>{f.file}</td>
                  <td>{f.purpose}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Findings */}
      {sortedFindings.length > 0 && (
        <div className="report-section">
          <h3>Findings ({sortedFindings.length})</h3>
          {sortedFindings.map((finding, i) => (
            <div key={i} className="finding-item">
              <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', gap: 12, marginBottom: 8 }}>
                <h4 style={{ margin: 0 }}>{finding.title}</h4>
                <SeverityBadge severity={finding.severity} />
              </div>
              <div className="file-ref">
                {finding.file_path}
                {finding.line_number ? `:${finding.line_number}` : ''}
              </div>
              <p><strong>Description:</strong> {finding.description}</p>
              <p><strong>Impact:</strong> {finding.impact}</p>
              <p><strong>Recommendation:</strong> {finding.recommendation}</p>
            </div>
          ))}
        </div>
      )}

      {/* Security Observations */}
      {report.security_observations?.length > 0 && (
        <div className="report-section">
          <h3>Security Observations</h3>
          <ul className="obs-list">
            {report.security_observations.map((o, i) => <li key={i}>{o}</li>)}
          </ul>
        </div>
      )}

      {/* Performance Observations */}
      {report.performance_observations?.length > 0 && (
        <div className="report-section">
          <h3>Performance Observations</h3>
          <ul className="obs-list">
            {report.performance_observations.map((o, i) => <li key={i}>{o}</li>)}
          </ul>
        </div>
      )}

      {/* Dependencies */}
      {report.dependencies?.length > 0 && (
        <div className="report-section">
          <h3>Dependencies</h3>
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Package</th>
                  <th>Version</th>
                  <th>Notes</th>
                </tr>
              </thead>
              <tbody>
                {report.dependencies.map((d, i) => (
                  <tr key={i}>
                    <td style={{ fontFamily: 'var(--font-mono)' }}>{d.name}</td>
                    <td style={{ fontFamily: 'var(--font-mono)', color: '#666' }}>{d.version || '—'}</td>
                    <td style={{ color: d.concern ? '#c00' : '#666' }}>{d.concern || '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Test Results */}
      {report.test_results && (
        <div className="report-section">
          <h3>Test Results</h3>
          <div style={{ display: 'flex', gap: 16, alignItems: 'center', flexWrap: 'wrap' }}>
            <span className={`badge badge-${report.test_results.status === 'passed' ? 'complete' : report.test_results.status === 'failed' ? 'failed' : 'pending'}`}>
              {report.test_results.status}
            </span>
            <span style={{ fontFamily: 'var(--font-mono)', fontSize: 12 }}>{report.test_results.framework}</span>
            {report.test_results.passed !== undefined && (
              <span style={{ fontFamily: 'var(--font-mono)', fontSize: 12 }}>
                ✓ {report.test_results.passed} passed
                {report.test_results.failed !== undefined && ` / ✕ ${report.test_results.failed} failed`}
              </span>
            )}
          </div>
          {report.test_results.note && (
            <p style={{ marginTop: 8, color: '#555', fontSize: 13 }}>{report.test_results.note}</p>
          )}
        </div>
      )}

      {/* Positives */}
      {report.positives?.length > 0 && (
        <div className="report-section">
          <h3>Strengths</h3>
          <ul className="obs-list">
            {report.positives.map((p, i) => <li key={i}>{p}</li>)}
          </ul>
        </div>
      )}

      {/* Improvements */}
      {report.improvements?.length > 0 && (
        <div className="report-section">
          <h3>Areas for Improvement</h3>
          <ul className="obs-list">
            {report.improvements.map((p, i) => <li key={i}>{p}</li>)}
          </ul>
        </div>
      )}

      {/* Recommendations */}
      {report.recommendations?.length > 0 && (
        <div className="report-section">
          <h3>Recommendations</h3>
          <ul className="obs-list">
            {report.recommendations.map((r, i) => <li key={i}>{r}</li>)}
          </ul>
        </div>
      )}

      {/* Conclusion */}
      {report.conclusion && (
        <div className="report-section">
          <h3>Conclusion</h3>
          <p style={{ color: '#333', lineHeight: 1.8 }}>{report.conclusion}</p>
        </div>
      )}

      {/* Bottom action bar */}
      {(onDownloadPdf || onContinueChat) && (
        <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap', paddingTop: 24, borderTop: '2px solid #000', marginTop: 8 }}>
          {onDownloadPdf && (
            <button className="btn" onClick={onDownloadPdf}>
              <FileDown size={16} /> DOWNLOAD PDF
            </button>
          )}
          {onContinueChat && (
            <button className="btn btn-outline" onClick={onContinueChat}>
              <MessageSquare size={16} /> CONTINUE CHAT
            </button>
          )}
        </div>
      )}
    </div>
  );
};
