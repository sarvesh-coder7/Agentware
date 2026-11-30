export interface Finding {
  title: string;
  severity: 'Critical' | 'High' | 'Medium' | 'Low';
  file_path: string;
  line_number?: number;
  description: string;
  impact: string;
  recommendation: string;
}

export interface TechStack {
  languages: string[];
  frameworks: string[];
  databases: string[];
  tools: string[];
}

export interface FileResponsibility {
  file: string;
  purpose: string;
}

export interface Dependency {
  name: string;
  version?: string;
  concern?: string;
}

export interface TestResults {
  framework: string;
  status: 'passed' | 'failed' | 'not_executed' | 'partial';
  note: string;
  passed?: number;
  failed?: number;
  skipped?: number;
}

export interface AnalysisReport {
  executive_summary: string;
  project_name: string;
  project_overview: string;
  tech_stack: TechStack;
  architecture: string;
  file_responsibilities: FileResponsibility[];
  code_quality_score: number;
  findings: Finding[];
  security_observations: string[];
  performance_observations: string[];
  dependencies: Dependency[];
  test_results: TestResults;
  positives: string[];
  improvements: string[];
  recommendations: string[];
  conclusion: string;
}

export interface Analysis {
  id: string;
  project_name: string;
  source_type: 'github' | 'upload' | 'paste' | 'code_paste';
  repo_url?: string;
  branch?: string;
  status: 'pending' | 'analyzing' | 'complete' | 'failed';
  report?: AnalysisReport;
  created_at: string;
  updated_at: string;
  error?: string;
}

export interface AnalysisStartResponse {
  analysis_id: string;
  status: string;
  project_name: string;
}

export interface ChatMessage {
  role: 'user' | 'assistant';
  content: string;
  timestamp?: string;
}

export interface ApiError {
  detail: string;
}

export interface ToastItem {
  id: string;
  message: string;
  type: 'success' | 'error' | 'info';
}
