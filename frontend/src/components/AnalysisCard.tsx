import React from 'react';
import { Analysis } from '../types';
import { Link } from 'react-router-dom';
import { SeverityBadge } from './SeverityBadge';
import { ExternalLink, Trash2, Eye, FileDown } from 'lucide-react';

interface AnalysisCardProps {
  analysis: Analysis;
  onDelete?: (id: string) => void;
  onDownloadPdf?: (analysis: Analysis) => void;
}

const statusClass: Record<string, string> = {
  pending: 'badge-pending',
  analyzing: 'badge-analyzing',
  complete: 'badge-complete',
  failed: 'badge-failed',
};

export const AnalysisCard: React.FC<AnalysisCardProps> = ({
  analysis,
  onDelete,
  onDownloadPdf,
}) => {
  const findings = analysis.report?.findings || [];
  const critical = findings.filter((f) => f.severity === 'Critical').length;
  const high = findings.filter((f) => f.severity === 'High').length;

  return (
    <div className="analysis-card">
      <div className="analysis-card-header">
        <div>
          <h3 className="analysis-card-title">{analysis.project_name}</h3>
          <div className="analysis-card-meta" style={{ marginTop: 6 }}>
            <span className={`badge ${statusClass[analysis.status] || 'badge-pending'}`}>
              {analysis.status}
            </span>
            <span className="source-tag">{analysis.source_type}</span>
            <span style={{ fontFamily: 'var(--font-mono)', fontSize: 11, color: '#666' }}>
              {new Date(analysis.created_at).toLocaleDateString()}
            </span>
          </div>
        </div>
        {analysis.report && (
          <div style={{ textAlign: 'right' }}>
            <div style={{ fontFamily: 'var(--font-heading)', fontSize: 28, fontWeight: 800 }}>
              {analysis.report.code_quality_score}
              <span style={{ fontSize: 14, color: '#777' }}>/10</span>
            </div>
            <div style={{ fontFamily: 'var(--font-mono)', fontSize: 10, color: '#777', letterSpacing: 1 }}>
              QUALITY SCORE
            </div>
          </div>
        )}
      </div>

      {analysis.repo_url && (
        <div style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 12, color: '#666' }}>
          <ExternalLink size={12} />
          <span style={{ fontFamily: 'var(--font-mono)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
            {analysis.repo_url}
          </span>
        </div>
      )}

      {analysis.report && (critical > 0 || high > 0) && (
        <div style={{ display: 'flex', gap: 8 }}>
          {critical > 0 && <SeverityBadge severity={`${critical} Critical`} />}
          {high > 0 && (
            <span className="badge badge-high">{high} High</span>
          )}
        </div>
      )}

      <div className="analysis-card-actions">
        {analysis.status === 'complete' && (
          <Link to={`/analysis/${analysis.id}`} className="btn btn-sm">
            <Eye size={14} /> View Report
          </Link>
        )}
        {analysis.status === 'complete' && onDownloadPdf && (
          <button className="btn btn-sm btn-outline" onClick={() => onDownloadPdf(analysis)}>
            <FileDown size={14} /> PDF
          </button>
        )}
        {onDelete && (
          <button
            className="btn btn-sm btn-outline"
            onClick={() => onDelete(analysis.id)}
            style={{ marginLeft: 'auto' }}
          >
            <Trash2 size={14} />
          </button>
        )}
      </div>
    </div>
  );
};
