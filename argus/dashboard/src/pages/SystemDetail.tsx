import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  apiErrorMessage,
  ComplianceStatus,
  downloadAuditPdf,
  fetchAlerts,
  fetchAuditRecords,
  fetchComplianceStatus,
  fetchRemediationTasks,
  fetchSnapshots,
  fetchSystem,
  formatTime,
  generateAudit,
  reclassifySystem,
  updateRemediationTask,
} from '../api/argusApi';
import { IconCheck, IconX } from '../components/Icons';
import { MarkdownView } from '../components/MarkdownView';

interface Citation {
  canonical_citation?: string;
  article?: string;
  annex?: string | null;
  point?: string | null;
  title?: string;
  excerpt?: string;
  page_number?: number;
  page?: number;
  citation_incomplete?: boolean;
}

interface Framework {
  status?: string;
  risk_tier?: string | null;
  confidence?: number | null;
  llm_provider?: string;
  llm_model?: string | null;
  needs_review?: boolean;
  needs_review_reasons?: string[];
  reasoning?: string;
  citations?: Citation[];
  exclusions_checked?: Citation[];
  obligations?: string[];
  retrieved_provisions?: Record<string, any>[];
}

function citationPages(citation: Citation, provisions: Record<string, any>[]) {
  if (citation.page_number != null || citation.page != null) return `Page ${citation.page_number ?? citation.page}`;
  const article = /^(?:Article\s+)?(\d+)(?:\(|$)/i.exec(citation.canonical_citation ?? citation.article ?? '');
  const annex = citation.annex ?? /^Annex\s+([IVXLCDM]+)/i.exec(citation.article ?? '')?.[1];
  const matches = provisions.filter((p) =>
    article
      ? p.section_type === 'article' && String(p.article_number) === article[1]
      : annex &&
        p.section_type === 'annex' &&
        p.annex_id === annex &&
        (!citation.point || `${p.annex_point}${p.annex_subpoint ? `(${p.annex_subpoint})` : ''}` === citation.point)
  );
  const pages = [
    ...new Set(
      matches
        .map((p) => p.page_number ?? (typeof p.page === 'number' ? p.page + 1 : undefined))
        .filter((p): p is number => typeof p === 'number')
    ),
  ].sort((a, b) => a - b);
  return pages.length ? `Official EU AI Act page${pages.length > 1 ? 's' : ''}: ${pages.join(', ')}` : 'Indexed provision';
}

function CitationList({ citations, provisions }: { citations: Citation[]; provisions: Record<string, any>[] }) {
  return citations.length ? (
    <ul className="citation-list">
      {citations.map((c, index) => (
        <li className="citation-item" key={index}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
            <strong style={{ color: '#1d4ed8' }}>{c.canonical_citation ?? c.article ?? 'Citation'}</strong>
            <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
              {citationPages(c, provisions)}
              {c.citation_incomplete ? ' · Needs specificity review' : ''}
            </span>
          </div>
          {c.title && <div style={{ fontWeight: 600, fontSize: '0.88rem', marginTop: '0.25rem' }}>{c.title}</div>}
          {c.excerpt && <p style={{ margin: '0.3rem 0 0', fontSize: '0.84rem', color: 'var(--text-secondary)' }}>{c.excerpt}</p>}
        </li>
      ))}
    </ul>
  ) : (
    <p style={{ color: 'var(--text-muted)', fontSize: '0.88rem' }}>None recorded.</p>
  );
}

function SystemDetailPage() {
  const { systemId } = useParams();
  const [system, setSystem] = useState<any>(null);
  const [snapshots, setSnapshots] = useState<any[]>([]);
  const [compliance, setCompliance] = useState<ComplianceStatus | null>(null);
  const [alerts, setAlerts] = useState<any[]>([]);
  const [tasks, setTasks] = useState<any[]>([]);
  const [latestAuditRecord, setLatestAuditRecord] = useState<any | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [auditStatus, setAuditStatus] = useState('');
  const [downloading, setDownloading] = useState(false);
  const [generatingAudit, setGeneratingAudit] = useState(false);
  const [reclassifying, setReclassifying] = useState(false);

  async function loadData() {
    if (!systemId) return;
    setLoading(true);
    setError('');
    try {
      const results = await Promise.allSettled([
        fetchSystem(systemId),
        fetchAuditRecords(systemId),
        fetchSnapshots(systemId, 20),
        Promise.all([fetchAlerts(systemId), fetchAlerts(systemId, true)]),
        fetchComplianceStatus(systemId),
        fetchRemediationTasks(systemId),
      ]);

      if (results[0].status === 'fulfilled') setSystem(results[0].value);
      else setError(apiErrorMessage(results[0].reason, 'Could not load system details.'));

      if (results[1].status === 'fulfilled') setLatestAuditRecord(results[1].value?.[0] ?? null);
      if (results[2].status === 'fulfilled') setSnapshots(results[2].value ?? []);
      if (results[3].status === 'fulfilled') {
        setAlerts(results[3].value.flat().sort((a: any, b: any) => b.created_at.localeCompare(a.created_at)));
      }
      if (results[4].status === 'fulfilled') setCompliance(results[4].value);
      if (results[5].status === 'fulfilled') setTasks(results[5].value ?? []);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadData();
  }, [systemId]);

  async function handleDownloadAudit() {
    if (!latestAuditRecord?.id) return;
    setDownloading(true);
    setAuditStatus('Downloading audit dossier PDF...');
    try {
      await downloadAuditPdf(latestAuditRecord.id);
      setAuditStatus('Download started.');
    } catch (e) {
      setAuditStatus(apiErrorMessage(e, 'Failed to download audit PDF.'));
    } finally {
      setDownloading(false);
    }
  }

  async function handleGenerateNewAudit() {
    if (!systemId || generatingAudit) return;
    setGeneratingAudit(true);
    setAuditStatus('Compiling statutory PDF dossier...');
    try {
      const newRecord = await generateAudit(systemId);
      setLatestAuditRecord(newRecord);
      setAuditStatus(`Compiled! SHA-256: ${newRecord.content_hash?.substring(0, 18)}...`);
      await loadData();
    } catch (e) {
      setAuditStatus(apiErrorMessage(e, 'Failed to compile audit dossier.'));
    } finally {
      setGeneratingAudit(false);
    }
  }

  async function handleReclassify() {
    if (!systemId || reclassifying) return;
    setReclassifying(true);
    try {
      await reclassifySystem(systemId);
      await loadData();
    } catch (e) {
      setError(apiErrorMessage(e, 'Failed to reclassify system.'));
    } finally {
      setReclassifying(false);
    }
  }

  async function handleTaskStatus(taskId: string, nextStatus: string) {
    try {
      await updateRemediationTask(taskId, { status: nextStatus });
      await loadData();
    } catch (e) {
      setError(apiErrorMessage(e, 'Could not update remediation task.'));
    }
  }

  if (loading) return <div className="card">Loading system governance dossier...</div>;
  if (!system) return <div className="error-message">{error || 'System not found.'}</div>;

  const score = compliance?.compliance_score ?? 0;
  const scoreColor = score >= 80 ? '#059669' : score >= 50 ? '#d97706' : '#dc2626';
  const latestSnapshot = snapshots[0] ?? null;

  const trendData = [...snapshots]
    .reverse()
    .map((s, idx) => ({
      run: `#${idx + 1}`,
      dp: Number((s.demographic_parity_diff ?? 0).toFixed(4)),
      eo: Number((s.equalized_odds_diff ?? 0).toFixed(4)),
      psi: Number((s.psi_score ?? 0).toFixed(4)),
    }));

  return (
    <div className="detail-stack">
      <div className="page-header" style={{ marginBottom: 0 }}>
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', flexWrap: 'wrap' }}>
            <h1 className="page-title">{system.name}</h1>
            <span className={`status-pill ${system.risk_tier}`}>{system.risk_tier ?? 'UNCLASSIFIED'}</span>
          </div>
          <p className="page-subtitle">
            <code>{system.system_id}</code> · Version {system.version ?? '1.0.0'} · Owner: {system.owner_team}
          </p>
        </div>
        <div className="button-group">
          <Link to={`/model-lab?system=${system.system_id}`} className="btn">
            Open in Model Lab &rarr;
          </Link>
          <button type="button" className="btn btn-secondary" disabled={reclassifying} onClick={() => void handleReclassify()}>
            {reclassifying ? 'Reclassifying...' : 'Re-run EU AI Act Classification'}
          </button>
          <Link to="/registry" className="btn btn-secondary">
            Back to Registry
          </Link>
        </div>
      </div>

      {error && <div className="error-message">{error}</div>}

      {/* Overview */}
      <section className="card">
        <h2 className="section-heading">System Purpose &amp; Scope</h2>
        <p style={{ margin: '0 0 1rem', lineHeight: 1.6, color: 'var(--text-secondary)' }}>{system.purpose}</p>
        <div style={{ display: 'flex', gap: '1.5rem', flexWrap: 'wrap', fontSize: '0.86rem', color: 'var(--text-secondary)' }}>
          <div><strong>Architecture:</strong> {system.model_type || 'Unspecified'}</div>
          <div><strong>Output:</strong> {system.output_type || 'Unspecified'}</div>
          <div><strong>Jurisdictions:</strong> {(system.jurisdictions || []).join(', ')}</div>
          <div><strong>Data Sources:</strong> {(system.data_sources || []).join(', ') || 'Not specified'}</div>
          <div><strong>Demographics:</strong> {(system.affected_demographics || []).join(', ') || 'None specified'}</div>
        </div>
      </section>

      {/* Explainable 10-Control Compliance Scorecard */}
      <section className="card" style={{ borderLeft: `5px solid ${scoreColor}` }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '1rem', marginBottom: '0.85rem' }}>
          <div>
            <h2 className="section-heading" style={{ margin: 0 }}>Evidence-Based Compliance Scorecard</h2>
            <p style={{ margin: '0.25rem 0 0', fontSize: '0.84rem', color: 'var(--text-muted)' }}>
              {compliance?.score_explanation || 'Computed from 10 live governance controls.'}
            </p>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
            <div style={{ fontSize: '2rem', fontWeight: 800, color: scoreColor }}>{score}%</div>
            <span className={`status-pill ${score >= 80 ? 'RESOLVED' : score >= 50 ? 'WARNING' : 'CRITICAL'}`}>
              {score >= 80 ? 'COMPLIANT' : score >= 50 ? 'NEEDS ATTENTION' : 'NON-COMPLIANT'}
            </span>
          </div>
        </div>

        <div style={{ background: '#e2e8f0', borderRadius: '999px', height: '9px', overflow: 'hidden', marginBottom: '1.15rem' }}>
          <div style={{ width: `${score}%`, height: '100%', background: scoreColor, transition: 'width 0.4s ease' }} />
        </div>

        {compliance?.checks && compliance.checks.length > 0 && (
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))', gap: '0.65rem' }}>
            {compliance.checks.map((chk) => (
              <div
                key={chk.id}
                style={{
                  display: 'flex',
                  gap: '0.6rem',
                  alignItems: 'flex-start',
                  padding: '0.7rem 0.85rem',
                  borderRadius: '0.6rem',
                  border: '1px solid var(--border)',
                  background: chk.passed ? '#f0fdf4' : '#fef2f2',
                }}
              >
                <span style={{ color: chk.passed ? '#059669' : '#dc2626', marginTop: '0.15rem', flexShrink: 0 }}>
                  {chk.passed ? <IconCheck size={16} /> : <IconX size={16} />}
                </span>
                <div style={{ fontSize: '0.82rem' }}>
                  <div style={{ fontWeight: 700, color: '#0f172a' }}>
                    {chk.title} <span style={{ color: '#64748b', fontWeight: 500 }}>({chk.weight} pts)</span>
                  </div>
                  <div style={{ color: '#475569', marginTop: '0.15rem' }}>{chk.detail}</div>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* Regulatory Assessment & Legal Citations */}
      <section className="detail-stack">
        {Object.entries((system.regulatory_citations ?? {}) as Record<string, Framework>).map(([name, framework]) => (
          <article className="card" key={name}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.5rem', marginBottom: '0.75rem' }}>
              <h2 className="section-heading" style={{ margin: 0 }}>{name.replace(/_/g, ' ')} Assessment</h2>
              <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
                <span className={`status-pill ${framework.risk_tier || 'UNCLASSIFIED'}`}>
                  {framework.risk_tier ?? framework.status ?? 'Not assessed'}
                </span>
                <span className={`status-pill ${framework.needs_review ? 'WARNING' : 'RESOLVED'}`}>
                  {framework.needs_review ? 'Human Review Required' : 'Cleared'}
                </span>
              </div>
            </div>

            <div style={{ fontSize: '0.84rem', color: 'var(--text-muted)', marginBottom: '0.85rem' }}>
              Confidence:{' '}
              <strong>{typeof framework.confidence === 'number' ? `${(framework.confidence * 100).toFixed(0)}%` : 'N/A'}</strong>{' '}
              · Classifier Engine:{' '}
              <strong>{framework.llm_provider === 'none' ? 'Deterministic Grounded Rule Engine' : `${framework.llm_provider} (${framework.llm_model})`}</strong>
              {framework.needs_review_reasons?.length ? ` · Review flags: ${framework.needs_review_reasons.join(', ')}` : ''}
            </div>

            <div className="explain-box" style={{ marginBottom: '1rem' }}>
              <strong style={{ display: 'block', marginBottom: '0.3rem', color: '#0f172a' }}>Step-by-Step Regulatory Reasoning</strong>
              <span className="preserve-text">{framework.reasoning || 'Not supplied'}</span>
            </div>

            <div className="grid-two">
              <div>
                <h3 style={{ fontSize: '0.92rem', margin: '0 0 0.5rem' }}>Supporting Statutory Citations</h3>
                <CitationList citations={framework.citations ?? []} provisions={framework.retrieved_provisions ?? []} />

                {!!framework.exclusions_checked?.length && (
                  <div style={{ marginTop: '1rem' }}>
                    <h3 style={{ fontSize: '0.92rem', margin: '0 0 0.5rem' }}>Exclusions &amp; Carve-outs Checked</h3>
                    <CitationList citations={framework.exclusions_checked} provisions={framework.retrieved_provisions ?? []} />
                  </div>
                )}
              </div>

              <div>
                <h3 style={{ fontSize: '0.92rem', margin: '0 0 0.5rem' }}>Mandatory Governance Obligations</h3>
                {framework.obligations?.length ? (
                  <ul style={{ margin: 0, paddingLeft: '1.2rem', display: 'grid', gap: '0.35rem', fontSize: '0.86rem', color: 'var(--text-secondary)' }}>
                    {framework.obligations.map((ob, i) => (
                      <li key={i}>{ob}</li>
                    ))}
                  </ul>
                ) : (
                  <p style={{ color: 'var(--text-muted)', fontSize: '0.86rem' }}>No specific obligations listed.</p>
                )}
              </div>
            </div>
          </article>
        ))}
      </section>

      {/* Fairness & Drift Trend History */}
      <section className="card">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.5rem', marginBottom: '0.85rem' }}>
          <div>
            <h2 className="section-heading" style={{ margin: 0 }}>Fairness &amp; Drift Telemetry History</h2>
            <p style={{ margin: '0.2rem 0 0', fontSize: '0.84rem', color: 'var(--text-muted)' }}>
              {latestSnapshot
                ? `Latest evaluation: ${formatTime(latestSnapshot.evaluated_at)} (${latestSnapshot.sample_size?.toLocaleString()} records)`
                : 'No monitoring snapshots recorded yet.'}
            </p>
          </div>
          <Link to={`/model-lab?system=${system.system_id}`} className="btn btn-secondary btn-sm">
            Run New Evaluation &rarr;
          </Link>
        </div>

        {trendData.length > 0 && (
          <div style={{ width: '100%', height: 230, marginBottom: '1rem' }}>
            <ResponsiveContainer>
              <LineChart data={trendData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="run" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: '12px' }} />
                <Line type="monotone" dataKey="dp" name="Demographic Parity Diff" stroke="#dc2626" strokeWidth={2} />
                <Line type="monotone" dataKey="eo" name="Equalized Odds Diff" stroke="#d97706" strokeWidth={2} />
                <Line type="monotone" dataKey="psi" name="Overall PSI Drift" stroke="#2563eb" strokeWidth={2} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        )}

        {latestSnapshot && (
          <p style={{ margin: 0, fontSize: '0.86rem' }}>
            <strong>Drifted Features in Latest Run:</strong>{' '}
            {(latestSnapshot.drifted_features ?? []).join(', ') || 'None above threshold'}
          </p>
        )}
      </section>

      {/* Remediation Tasks & Alerts */}
      <div className="grid-two">
        <section className="card">
          <h2 className="section-heading">Remediation Tasks ({tasks.length})</h2>
          {tasks.length === 0 ? (
            <p style={{ color: 'var(--text-muted)', fontSize: '0.88rem' }}>
              No remediation tasks assigned yet. Create tasks from open alerts on the Monitoring page.
            </p>
          ) : (
            <div style={{ display: 'grid', gap: '0.65rem' }}>
              {tasks.map((t) => (
                <div key={t.id} style={{ border: '1px solid var(--border)', borderRadius: '0.65rem', padding: '0.8rem', background: '#f8fafc' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.5rem', marginBottom: '0.3rem' }}>
                    <strong style={{ fontSize: '0.88rem' }}>{t.title}</strong>
                    <span className={`status-pill ${t.status}`}>{t.status}</span>
                  </div>
                  <div style={{ fontSize: '0.8rem', color: 'var(--text-muted)', marginBottom: '0.5rem' }}>
                    Assigned: {t.assigned_to || 'Unassigned'}
                  </div>
                  {t.status !== 'RESOLVED' && t.status !== 'VERIFIED' && (
                    <div className="button-group">
                      {t.status === 'OPEN' && (
                        <button type="button" className="btn btn-secondary btn-sm" onClick={() => void handleTaskStatus(t.id, 'IN_PROGRESS')}>
                          Start Work
                        </button>
                      )}
                      <button type="button" className="btn btn-emerald btn-sm" onClick={() => void handleTaskStatus(t.id, 'RESOLVED')}>
                        Mark Resolved
                      </button>
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </section>

        <section className="card">
          <h2 className="section-heading">Model Card Documentation</h2>
          {system.model_card ? (
            <div style={{ maxHeight: '360px', overflowY: 'auto', paddingRight: '0.4rem' }}>
              <MarkdownView content={system.model_card} />
            </div>
          ) : (
            <p style={{ color: 'var(--text-muted)' }}>No model card recorded.</p>
          )}
        </section>
      </div>

      {/* Audit Dossier Section */}
      <section className="card">
        <h2 className="section-heading">Regulator-Ready Audit Dossier &amp; Integrity</h2>
        <p style={{ color: 'var(--text-muted)', fontSize: '0.88rem', marginTop: 0 }}>
          Compile an official PDF containing the classification, citations, snapshot history, alerts, and SHA-256 tamper-evidence hash.
        </p>

        <div className="button-group">
          <button className="btn" type="button" disabled={generatingAudit} onClick={() => void handleGenerateNewAudit()}>
            {generatingAudit ? 'Compiling PDF...' : 'Generate New PDF Dossier'}
          </button>
          <button
            className="btn btn-secondary"
            type="button"
            disabled={!latestAuditRecord?.id || downloading}
            onClick={() => void handleDownloadAudit()}
          >
            {downloading ? 'Downloading...' : 'Download Latest PDF'}
          </button>
          <Link to="/audit" className="btn btn-secondary">
            Open Tamper Verifier &rarr;
          </Link>
        </div>

        {auditStatus && <p style={{ marginTop: '0.75rem', fontWeight: 600, color: '#065f46' }}>{auditStatus}</p>}

        {latestAuditRecord && (
          <div style={{ marginTop: '0.85rem', padding: '0.85rem', background: '#f8fafc', borderRadius: '0.65rem', border: '1px solid var(--border)', fontSize: '0.84rem' }}>
            <div><strong>Latest Dossier ID:</strong> <code>{latestAuditRecord.id}</code></div>
            <div><strong>Generated At:</strong> {formatTime(latestAuditRecord.generated_at)}</div>
            <div style={{ marginTop: '0.25rem' }}>
              <strong>SHA-256 Hash:</strong> <code>{latestAuditRecord.content_hash ?? 'N/A'}</code>
            </div>
          </div>
        )}
      </section>

      {/* Alert list */}
      <section className="card">
        <h2 className="section-heading">System Alert History ({alerts.filter((a) => !a.resolved).length} Open)</h2>
        {alerts.length === 0 ? (
          <p style={{ color: 'var(--text-muted)' }}>No alerts recorded for this system.</p>
        ) : (
          <div style={{ display: 'grid', gap: '0.65rem' }}>
            {alerts.slice(0, 8).map((a) => (
              <div key={a.id} style={{ padding: '0.75rem', border: '1px solid var(--border)', borderRadius: '0.6rem', background: '#f8fafc' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.5rem' }}>
                  <strong>{a.title}</strong>
                  <span className={`status-pill ${a.resolved ? 'RESOLVED' : a.severity}`}>{a.resolved ? 'RESOLVED' : a.severity}</span>
                </div>
                <div style={{ fontSize: '0.83rem', color: 'var(--text-secondary)', marginTop: '0.25rem' }}>{a.description}</div>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}

export default SystemDetailPage;
