import axios from 'axios';

const configuredBaseUrl = import.meta.env.VITE_API_URL || 'http://localhost:8000';
const baseUrl = configuredBaseUrl.endsWith('/api/v1')
  ? configuredBaseUrl
  : `${configuredBaseUrl.replace(/\/$/, '')}/api/v1`;

const client = axios.create({
  baseURL: baseUrl,
  headers: {
    'Content-Type': 'application/json',
  },
});

export interface PlatformStatus {
  brand: string;
  engine: string;
  version: string;
  database: string;
  rag_corpus: { EU_AI_ACT: number; indexed: boolean };
  llm: { provider: string; model: string | null; mode: string };
  ml_domains: string[];
}

export async function fetchPlatformStatus(): Promise<PlatformStatus> {
  const response = await client.get('/platform/status');
  return response.data;
}

export async function fetchSystems(riskTier?: string, jurisdiction?: string) {
  const response = await client.get('/registry/systems', {
    params: {
      ...(riskTier ? { risk_tier: riskTier } : {}),
      ...(jurisdiction ? { jurisdiction } : {}),
    },
  });
  return response.data;
}

export async function fetchSystem(systemId: string) {
  const response = await client.get(`/registry/systems/${systemId}`);
  return response.data;
}

export async function deleteSystem(systemId: string) {
  await client.delete(`/registry/systems/${systemId}`);
}

export async function fetchAlerts(systemId?: string, resolved = false) {
  const response = await client.get('/monitoring/alerts', {
    params: { ...(systemId ? { system_id: systemId } : {}), resolved },
  });
  return response.data;
}

export async function resolveAlert(alertId: string) {
  const response = await client.post(`/monitoring/alerts/${alertId}/resolve`, {
    resolved_by: 'governance-officer@axiom.local',
  });
  return response.data;
}

export async function registerSystem(payload: Record<string, any>) {
  const response = await client.post('/registry/systems', payload);
  return response.data;
}

export async function reclassifySystem(systemId: string) {
  const response = await client.post(`/registry/systems/${systemId}/reclassify`);
  return response.data;
}

export interface ComplianceCheckItem {
  id: string;
  title: string;
  category: string;
  weight: number;
  passed: boolean;
  detail: string;
}

export interface ComplianceStatus {
  system_id: string;
  risk_tier: string;
  compliance_score: number;
  checks_passed: number;
  checks_failed: number;
  open_alerts: number;
  open_remediation_tasks: number;
  checks?: ComplianceCheckItem[];
  score_explanation?: string;
}

export async function fetchComplianceStatus(systemId: string): Promise<ComplianceStatus> {
  const response = await client.get(`/monitoring/systems/${systemId}/compliance`);
  return response.data;
}

export async function askGovernanceQuestion(question: string) {
  const response = await client.post('/qa/ask', { question });
  return response.data;
}

export async function fetchSnapshots(systemId: string, limit = 20) {
  const response = await client.get(`/monitoring/systems/${systemId}/snapshots`, { params: { limit } });
  return response.data;
}

export async function fetchLatestSnapshot(systemId: string) {
  const snapshots = await fetchSnapshots(systemId, 1);
  return snapshots[0] ?? null;
}

export async function fetchRemediationTasks(systemId?: string) {
  const response = await client.get('/monitoring/remediation-tasks', {
    params: systemId ? { system_id: systemId } : {},
  });
  return response.data;
}

export async function createRemediationTask(payload: {
  system_id: string;
  title: string;
  description?: string;
  assigned_to?: string;
  due_days?: number;
}) {
  const response = await client.post('/monitoring/remediation-tasks', payload);
  return response.data;
}

export async function updateRemediationTask(taskId: string, payload: { status?: string; assigned_to?: string }) {
  const response = await client.patch(`/monitoring/remediation-tasks/${taskId}`, payload);
  return response.data;
}

export async function fetchRegulatoryUpdates() {
  const response = await client.get('/registry/regulatory-updates');
  return response.data;
}

export async function propagateRegulatoryUpdate(content: string) {
  const response = await client.post('/registry/regulatory-updates/propagate', { content });
  return response.data;
}

export function apiErrorMessage(error: unknown, fallback: string) {
  if (axios.isAxiosError(error) && typeof error.response?.data?.detail === 'string') {
    return `${fallback} ${error.response.data.detail}`;
  }
  return fallback;
}

export function formatTime(value?: string) {
  if (!value) return 'Not available';
  const date = new Date(/(?:Z|[+-]\d{2}:\d{2})$/i.test(value) ? value : `${value}Z`);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString();
}

export async function fetchAuditRecords(systemId?: string) {
  const response = await client.get('/audit/records', {
    params: systemId ? { system_id: systemId } : {},
  });
  return response.data;
}

export async function generateAudit(systemId: string) {
  const response = await client.post('/audit/generate-dossier', {
    system_id: systemId,
    requested_by: 'governance-officer@axiom.local',
  });
  return response.data;
}

export async function downloadAuditPdf(recordId: string) {
  const response = await client.get(`/audit/records/${recordId}/download`, {
    responseType: 'blob',
  });

  const blobUrl = window.URL.createObjectURL(new Blob([response.data], { type: 'application/pdf' }));
  const link = document.createElement('a');
  link.href = blobUrl;
  link.download = `${recordId}.pdf`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.URL.revokeObjectURL(blobUrl);
}

export async function verifyAuditPdfServer(recordId: string, file: File) {
  const formData = new FormData();
  formData.append('file', file);
  const response = await client.post(`/audit/records/${recordId}/verify`, formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  });
  return response.data;
}

export async function fetchModelInfo(systemId?: string, domain?: string) {
  const response = await client.get('/model-lab/info', {
    params: {
      ...(systemId ? { system_id: systemId } : {}),
      ...(domain ? { domain } : {}),
    },
  });
  return response.data;
}

export async function runPrediction(payload: Record<string, any>) {
  const response = await client.post('/model-lab/predict', payload);
  return response.data;
}

export async function runBatchEvaluation(
  systemId: string,
  nSamples = 1000,
  driftMagnitude = 0.4,
  domain?: string
) {
  const response = await client.post('/model-lab/run-evaluation', {
    system_id: systemId,
    ...(domain ? { domain } : {}),
    n_samples: nSamples,
    drift_magnitude: driftMagnitude,
  });
  return response.data;
}

export async function submitCustomEvaluation(payload: Record<string, any>) {
  const response = await client.post('/monitoring/evaluate', payload);
  return response.data;
}

export async function resetDemo() {
  const response = await client.post('/model-lab/reset-demo');
  return response.data;
}

export async function retrainDemoModel(domain = 'credit') {
  const response = await client.post('/model-lab/retrain', null, { params: { domain } });
  return response.data;
}

export default client;
