import { FormEvent, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  apiErrorMessage,
  createRemediationTask,
  fetchAlerts,
  fetchRegulatoryUpdates,
  fetchRemediationTasks,
  fetchSystem,
  fetchSystems,
  formatTime,
  propagateRegulatoryUpdate,
  resolveAlert,
  updateRemediationTask,
} from '../api/argusApi';
import { IconAlert, IconCheck } from '../components/Icons';

export interface Alert {
  id: string;
  system_id: string;
  alert_type: string;
  severity: string;
  title: string;
  description: string;
  payload?: {
    metric?: string;
    affected_feature?: string | null;
    value?: number;
    threshold?: number;
    protected_attribute?: string;
    compared_groups?: string[];
  };
  regulatory_references?: string[];
  created_at: string;
  resolved: boolean;
}

export function metricLabel(metric?: string) {
  if (!metric) return 'Metric';
  return metric.toLowerCase() === 'psi' ? 'PSI (Input Drift)' : metric.replace(/_/g, ' ');
}

export function metricValue(value?: number | null) {
  return typeof value === 'number' ? value.toFixed(4) : 'Not supplied';
}

function explainAlertMetric(alert: Alert): string {
  const metric = alert.payload?.metric?.toLowerCase();
  if (metric === 'demographic_parity') {
    return 'Demographic parity measures the gap in positive prediction rates between protected demographic groups. Breaching the threshold indicates disparate selection outcomes requiring EU AI Act Art. 10 bias review.';
  }
  if (metric === 'equalized_odds') {
    return 'Equalized odds measures disparity in True Positive and False Positive rates across protected groups. High values mean error burdens fall disproportionately on specific subgroups.';
  }
  if (metric === 'psi') {
    return `Population Stability Index (PSI) tracks statistical shift in "${alert.payload?.affected_feature || 'input feature'}" compared to training baselines. Values above 0.25 signal severe distribution drift requiring model recalibration.`;
  }
  return alert.description || 'Governance policy threshold triggered during system evaluation.';
}

export function AlertDetails({ alert }: { alert: Alert }) {
  const metric = metricLabel(alert.payload?.metric);
  const val = alert.payload?.value;
  const thr = alert.payload?.threshold;
  const pct = typeof val === 'number' && typeof thr === 'number' && thr > 0 ? Math.min(100, (val / (thr * 1.5)) * 100) : 0;

  return (
    <div style={{ display: 'grid', gap: '0.65rem' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.5rem' }}>
        <strong style={{ fontSize: '1rem', display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
          <IconAlert size={16} style={{ color: alert.severity === 'CRITICAL' ? '#dc2626' : '#d97706' }} />
          {alert.title.replace(/psi violation/gi, 'PSI Violation')}
        </strong>
        <div style={{ display: 'flex', gap: '0.45rem', alignItems: 'center' }}>
          <span className={`status-pill ${alert.severity}`}>{alert.severity}</span>
          <span className={`status-pill ${alert.resolved ? 'RESOLVED' : 'OPEN'}`}>
            {alert.resolved ? 'Resolved' : 'Open'}
          </span>
        </div>
      </div>

      <div className="explain-box">{explainAlertMetric(alert)}</div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(190px, 1fr))', gap: '0.65rem', fontSize: '0.84rem' }}>
        <div style={{ background: '#f8fafc', padding: '0.65rem', borderRadius: '0.55rem', border: '1px solid var(--border)' }}>
          <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)', textTransform: 'uppercase', fontWeight: 700 }}>Observed vs Threshold</div>
          <div style={{ fontWeight: 700, marginTop: '0.2rem' }}>
            {metricValue(val)} <span style={{ color: 'var(--text-muted)', fontWeight: 500 }}>/ {metricValue(thr)}</span>
          </div>
          {pct > 0 && (
            <div style={{ background: '#e2e8f0', height: '6px', borderRadius: '999px', marginTop: '0.35rem', overflow: 'hidden' }}>
              <div style={{ width: `${pct}%`, height: '100%', background: alert.severity === 'CRITICAL' ? '#dc2626' : '#d97706' }} />
            </div>
          )}
        </div>

        <div style={{ background: '#f8fafc', padding: '0.65rem', borderRadius: '0.55rem', border: '1px solid var(--border)' }}>
          <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)', textTransform: 'uppercase', fontWeight: 700 }}>Scope &amp; Attribute</div>
          <div style={{ fontWeight: 600, marginTop: '0.2rem' }}>
            {metric}
            {alert.payload?.affected_feature ? `: ${alert.payload.affected_feature}` : ''}
          </div>
          {alert.payload?.compared_groups?.length ? (
            <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>
              Groups: {alert.payload.compared_groups.join(' vs ')}
            </div>
          ) : null}
        </div>

        <div style={{ background: '#f8fafc', padding: '0.65rem', borderRadius: '0.55rem', border: '1px solid var(--border)' }}>
          <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)', textTransform: 'uppercase', fontWeight: 700 }}>Statutory Reference</div>
          <div style={{ fontWeight: 600, marginTop: '0.2rem', color: '#1e40af' }}>
            {(alert.regulatory_references ?? []).join('; ') || 'Internal Policy Limit'}
          </div>
          <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>Logged: {formatTime(alert.created_at)}</div>
        </div>
      </div>
    </div>
  );
}

function MonitoringPage() {
  const [tab, setTab] = useState<'alerts' | 'tasks' | 'updates'>('alerts');
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [tasks, setTasks] = useState<any[]>([]);
  const [updates, setUpdates] = useState<any[]>([]);
  const [systems, setSystems] = useState<Array<{ system_id: string; name: string }>>([]);
  const [systemInfoMap, setSystemInfoMap] = useState<Record<string, { name: string; slug: string }>>({});

  // Filters
  const [statusFilter, setStatusFilter] = useState<'OPEN' | 'RESOLVED' | 'ALL'>('OPEN');
  const [severityFilter, setSeverityFilter] = useState<string>('ALL');
  const [systemFilter, setSystemFilter] = useState<string>('ALL');

  // Regulatory update form
  const [regUpdateText, setRegUpdateText] = useState(
    'EU AI Act Implementing Guidance Update: High-risk creditworthiness and loan scoring providers must maintain automated operational logs under Article 12 for a minimum retention window of 24 months and document age-group fairness thresholds.'
  );
  const [propagating, setPropagating] = useState(false);

  const [loading, setLoading] = useState(true);
  const [resolving, setResolving] = useState<string | null>(null);
  const [creatingTaskId, setCreatingTaskId] = useState<string | null>(null);
  const [statusMsg, setStatusMsg] = useState('');
  const [error, setError] = useState('');

  async function refreshData() {
    const [open, resolved, taskList, updateList] = await Promise.all([
      fetchAlerts(undefined, false),
      fetchAlerts(undefined, true),
      fetchRemediationTasks().catch(() => []),
      fetchRegulatoryUpdates().catch(() => []),
    ]);
    setAlerts([...open, ...resolved].sort((a, b) => b.created_at.localeCompare(a.created_at)));
    setTasks(taskList);
    setUpdates(updateList);
  }

  useEffect(() => {
    async function load() {
      try {
        const sysList = await fetchSystems();
        setSystems(sysList);
        const details = await Promise.all(sysList.map((s: { system_id: string }) => fetchSystem(s.system_id)));
        setSystemInfoMap(
          Object.fromEntries(
            details.flatMap((s) => [
              [s.id, { name: s.name, slug: s.system_id }],
              [s.system_id, { name: s.name, slug: s.system_id }],
            ])
          )
        );
        await refreshData();
      } catch (e) {
        setError(apiErrorMessage(e, 'Could not load monitoring telemetry.'));
      } finally {
        setLoading(false);
      }
    }
    void load();
  }, []);

  async function handleResolve(id: string) {
    setResolving(id);
    setError('');
    setStatusMsg('');
    try {
      await resolveAlert(id);
      await refreshData();
      setStatusMsg('Alert marked as resolved in PostgreSQL audit log.');
    } catch (e) {
      setError(apiErrorMessage(e, 'Could not resolve the alert.'));
    } finally {
      setResolving(null);
    }
  }

  async function handleCreateTaskFromAlert(alert: Alert) {
    const sysInfo = systemInfoMap[alert.system_id];
    if (!sysInfo?.slug) return;
    setCreatingTaskId(alert.id);
    setError('');
    setStatusMsg('');
    try {
      await createRemediationTask({
        system_id: sysInfo.slug,
        title: `Remediate ${alert.title} (${alert.payload?.affected_feature || 'model'})`,
        description: `${explainAlertMetric(alert)} Observed ${metricValue(alert.payload?.value)} vs limit ${metricValue(alert.payload?.threshold)}.`,
        due_days: alert.severity === 'CRITICAL' ? 7 : 21,
      });
      await refreshData();
      setStatusMsg(`Remediation task created for ${sysInfo.name}.`);
    } catch (e) {
      setError(apiErrorMessage(e, 'Failed to create remediation task.'));
    } finally {
      setCreatingTaskId(null);
    }
  }

  async function handleUpdateTaskStatus(taskId: string, nextStatus: string) {
    setError('');
    try {
      await updateRemediationTask(taskId, { status: nextStatus });
      await refreshData();
    } catch (e) {
      setError(apiErrorMessage(e, 'Failed to update task status.'));
    }
  }

  async function handlePropagateUpdate(e: FormEvent) {
    e.preventDefault();
    if (regUpdateText.trim().length < 20) return;
    setPropagating(true);
    setError('');
    setStatusMsg('');
    try {
      const res = await propagateRegulatoryUpdate(regUpdateText);
      await refreshData();
      setStatusMsg(`Regulatory update propagated: ${res.tasks_created ?? 0} remediation task(s) and alert(s) generated.`);
    } catch (e) {
      setError(apiErrorMessage(e, 'Regulatory propagation failed.'));
    } finally {
      setPropagating(false);
    }
  }

  const openAlerts = alerts.filter((a) => !a.resolved);
  const criticalOpen = openAlerts.filter((a) => a.severity === 'CRITICAL').length;
  const openTasks = tasks.filter((t) => !['RESOLVED', 'VERIFIED'].includes(t.status));

  const visibleAlerts = alerts.filter((a) => {
    if (statusFilter === 'OPEN' && a.resolved) return false;
    if (statusFilter === 'RESOLVED' && !a.resolved) return false;
    if (severityFilter !== 'ALL' && a.severity !== severityFilter) return false;
    if (systemFilter !== 'ALL' && systemInfoMap[a.system_id]?.slug !== systemFilter) return false;
    return true;
  });

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Continuous Monitoring, Alerts &amp; Remediation</h1>
          <p className="page-subtitle">
            Investigate fairness and PSI drift alerts with plain-language metric explanations, assign remediation workflows, and propagate regulatory updates.
          </p>
        </div>
        <div className="tabs">
          <button type="button" className={`tab-btn ${tab === 'alerts' ? 'active' : ''}`} onClick={() => setTab('alerts')}>
            Alerts ({openAlerts.length} Open)
          </button>
          <button type="button" className={`tab-btn ${tab === 'tasks' ? 'active' : ''}`} onClick={() => setTab('tasks')}>
            Remediation Tasks ({openTasks.length})
          </button>
          <button type="button" className={`tab-btn ${tab === 'updates' ? 'active' : ''}`} onClick={() => setTab('updates')}>
            Regulatory Propagation ({updates.length})
          </button>
        </div>
      </div>

      {/* KPI Summary */}
      <div className="grid-kpi">
        <div className="kpi-card">
          <span className="kpi-label">Open Critical Alerts</span>
          <div className="kpi-value" style={{ color: criticalOpen > 0 ? '#dc2626' : '#059669' }}>{criticalOpen}</div>
          <span className="kpi-hint">Immediate human review required</span>
        </div>
        <div className="kpi-card">
          <span className="kpi-label">Total Open Alerts</span>
          <div className="kpi-value" style={{ color: openAlerts.length > 0 ? '#d97706' : '#059669' }}>{openAlerts.length}</div>
          <span className="kpi-hint">{alerts.length - openAlerts.length} resolved historically</span>
        </div>
        <div className="kpi-card">
          <span className="kpi-label">Active Remediation Tasks</span>
          <div className="kpi-value" style={{ color: '#2563eb' }}>{openTasks.length}</div>
          <span className="kpi-hint">{tasks.length} total tasks tracked</span>
        </div>
        <div className="kpi-card">
          <span className="kpi-label">Regulatory Amendments</span>
          <div className="kpi-value" style={{ color: '#4f46e5' }}>{updates.length}</div>
          <span className="kpi-hint">Propagated across inventory</span>
        </div>
      </div>

      {error && <div className="error-message" style={{ marginBottom: '1rem' }}>{error}</div>}
      {statusMsg && <div className="success-message" style={{ marginBottom: '1rem' }}>{statusMsg}</div>}

      {tab === 'alerts' && (
        <>
          <div className="card" style={{ marginBottom: '1rem', padding: '1rem 1.25rem' }}>
            <div style={{ display: 'flex', gap: '0.75rem', flexWrap: 'wrap', alignItems: 'center' }}>
              <strong style={{ fontSize: '0.84rem' }}>Filter Alerts:</strong>
              <select
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value as any)}
                style={{ padding: '0.42rem 0.7rem', borderRadius: '0.5rem', border: '1px solid var(--border-strong)', fontSize: '0.84rem' }}
              >
                <option value="OPEN">Open Only</option>
                <option value="RESOLVED">Resolved Only</option>
                <option value="ALL">All Alerts</option>
              </select>
              <select
                value={severityFilter}
                onChange={(e) => setSeverityFilter(e.target.value)}
                style={{ padding: '0.42rem 0.7rem', borderRadius: '0.5rem', border: '1px solid var(--border-strong)', fontSize: '0.84rem' }}
              >
                <option value="ALL">All Severities</option>
                <option value="CRITICAL">CRITICAL</option>
                <option value="WARNING">WARNING</option>
                <option value="INFO">INFO</option>
              </select>
              <select
                value={systemFilter}
                onChange={(e) => setSystemFilter(e.target.value)}
                style={{ padding: '0.42rem 0.7rem', borderRadius: '0.5rem', border: '1px solid var(--border-strong)', fontSize: '0.84rem' }}
              >
                <option value="ALL">All Systems</option>
                {systems.map((s) => (
                  <option key={s.system_id} value={s.system_id}>
                    {s.name}
                  </option>
                ))}
              </select>
              <span style={{ marginLeft: 'auto', fontSize: '0.82rem', color: 'var(--text-muted)' }}>
                Showing {visibleAlerts.length} alert(s)
              </span>
            </div>
          </div>

          {loading ? (
            <div className="card">Loading governance alerts...</div>
          ) : visibleAlerts.length === 0 ? (
            <div className="card" style={{ color: 'var(--text-muted)' }}>
              No alerts match the selected filters.
            </div>
          ) : (
            <div className="detail-stack">
              {visibleAlerts.map((alert) => {
                const sysInfo = systemInfoMap[alert.system_id];
                return (
                  <article className="card" key={alert.id}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.55rem', flexWrap: 'wrap', gap: '0.5rem' }}>
                      <div style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>
                        System:{' '}
                        {sysInfo ? (
                          <Link to={`/systems/${sysInfo.slug}`} style={{ color: '#2563eb', fontWeight: 700, textDecoration: 'none' }}>
                            {sysInfo.name}
                          </Link>
                        ) : (
                          alert.system_id
                        )}
                      </div>
                      <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                        {alert.alert_type.replace(/_/g, ' ')}
                      </span>
                    </div>

                    <AlertDetails alert={alert} />

                    {!alert.resolved && (
                      <div className="button-group" style={{ marginTop: '0.9rem' }}>
                        <button
                          type="button"
                          className="btn btn-sm"
                          disabled={resolving !== null}
                          onClick={() => void handleResolve(alert.id)}
                        >
                          <IconCheck size={14} />
                          {resolving === alert.id ? 'Resolving...' : 'Resolve Alert'}
                        </button>
                        <button
                          type="button"
                          className="btn btn-secondary btn-sm"
                          disabled={creatingTaskId === alert.id}
                          onClick={() => void handleCreateTaskFromAlert(alert)}
                        >
                          {creatingTaskId === alert.id ? 'Creating Task...' : '+ Create Remediation Task'}
                        </button>
                      </div>
                    )}
                  </article>
                );
              })}
            </div>
          )}
        </>
      )}

      {tab === 'tasks' && (
        <div className="card">
          <h2 className="section-heading">Remediation Task Queue</h2>
          {tasks.length === 0 ? (
            <p style={{ color: 'var(--text-muted)' }}>
              No remediation tasks exist yet. Create one from an open alert or propagate a regulatory update.
            </p>
          ) : (
            <div className="table-wrap">
              <table className="table">
                <thead>
                  <tr>
                    <th>Task</th>
                    <th>System</th>
                    <th>Assignee</th>
                    <th>Due Date</th>
                    <th>Status</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {tasks.map((t) => (
                    <tr key={t.id}>
                      <td>
                        <strong>{t.title}</strong>
                        <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)', maxWidth: '42ch' }}>{t.description}</div>
                      </td>
                      <td>
                        <Link to={`/systems/${t.system_id}`} style={{ color: '#2563eb', fontWeight: 600, textDecoration: 'none' }}>
                          {t.system_name}
                        </Link>
                      </td>
                      <td>{t.assigned_to || 'Unassigned'}</td>
                      <td>{t.due_date ? formatTime(t.due_date) : 'No deadline'}</td>
                      <td><span className={`status-pill ${t.status}`}>{t.status}</span></td>
                      <td>
                        <div className="button-group">
                          {t.status === 'OPEN' && (
                            <button type="button" className="btn btn-secondary btn-sm" onClick={() => void handleUpdateTaskStatus(t.id, 'IN_PROGRESS')}>
                              Start
                            </button>
                          )}
                          {!['RESOLVED', 'VERIFIED'].includes(t.status) && (
                            <button type="button" className="btn btn-emerald btn-sm" onClick={() => void handleUpdateTaskStatus(t.id, 'RESOLVED')}>
                              Resolve
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {tab === 'updates' && (
        <div className="grid-two" style={{ alignItems: 'start' }}>
          <div className="card">
            <h2 className="section-heading">Propagate Regulatory Amendment</h2>
            <p style={{ fontSize: '0.85rem', color: 'var(--text-muted)', marginTop: 0 }}>
              Submit an incoming regulatory bulletin or EU AI Act guidance note. The Regulatory Propagation Agent parses the update, identifies affected registered systems, and generates remediation tasks &amp; alerts.
            </p>
            <form onSubmit={handlePropagateUpdate}>
              <div className="form-field">
                <label htmlFor="reg-update-text">Regulatory Bulletin / Amendment Text</label>
                <textarea
                  id="reg-update-text"
                  rows={5}
                  required
                  value={regUpdateText}
                  onChange={(e) => setRegUpdateText(e.target.value)}
                />
              </div>
              <button type="submit" className="btn btn-indigo" disabled={propagating} style={{ width: '100%' }}>
                {propagating ? 'Analyzing Impact Across Registry...' : 'Propagate Update & Generate Tasks'}
              </button>
            </form>
          </div>

          <div className="card">
            <h2 className="section-heading">Ingested Regulatory Bulletins ({updates.length})</h2>
            {updates.length === 0 ? (
              <p style={{ color: 'var(--text-muted)' }}>No regulatory updates propagated yet.</p>
            ) : (
              <div style={{ display: 'grid', gap: '0.75rem' }}>
                {updates.map((u) => (
                  <div key={u.id} style={{ padding: '0.85rem', border: '1px solid var(--border)', borderRadius: '0.65rem', background: '#f8fafc' }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.5rem', marginBottom: '0.3rem' }}>
                      <strong>{u.title}</strong>
                      <span className="status-pill INFO">{u.framework}</span>
                    </div>
                    <p style={{ margin: '0 0 0.35rem', fontSize: '0.82rem', color: 'var(--text-secondary)' }}>{u.summary}</p>
                    <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                      Recorded: {formatTime(u.ingested_at)}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

export default MonitoringPage;
