import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  apiErrorMessage,
  ComplianceStatus,
  fetchAlerts,
  fetchComplianceStatus,
  fetchRemediationTasks,
  fetchSystems,
} from '../api/argusApi';
import { IconActivity, IconAlert, IconFlask, IconShieldCheck } from '../components/Icons';

interface SystemSummary {
  system_id: string;
  name: string;
  risk_tier: string;
  owner_team: string;
  jurisdictions: string[];
  version?: string;
  needs_review?: boolean;
}

const TIER_COLORS: Record<string, string> = {
  PROHIBITED: '#991b1b',
  HIGH_RISK: '#dc2626',
  LIMITED_RISK: '#d97706',
  MINIMAL_RISK: '#059669',
  UNCLASSIFIED: '#64748b',
};

function DashboardPage() {
  const [systems, setSystems] = useState<SystemSummary[]>([]);
  const [alerts, setAlerts] = useState<any[]>([]);
  const [tasks, setTasks] = useState<any[]>([]);
  const [complianceMap, setComplianceMap] = useState<Record<string, ComplianceStatus>>({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    async function load() {
      try {
        setLoading(true);
        const [sysList, openAlerts, remTasks] = await Promise.all([
          fetchSystems(),
          fetchAlerts(undefined, false),
          fetchRemediationTasks().catch(() => []),
        ]);
        setSystems(sysList);
        setAlerts(openAlerts);
        setTasks(remTasks.filter((t: any) => !['RESOLVED', 'VERIFIED'].includes(t.status)));

        const compEntries = await Promise.all(
          sysList.map(async (s: SystemSummary) => {
            try {
              const comp = await fetchComplianceStatus(s.system_id);
              return [s.system_id, comp] as const;
            } catch {
              return [s.system_id, null] as const;
            }
          })
        );
        const map: Record<string, ComplianceStatus> = {};
        for (const [id, comp] of compEntries) {
          if (comp) map[id] = comp;
        }
        setComplianceMap(map);
      } catch (err) {
        setError(apiErrorMessage(err, 'Failed to load governance overview.'));
      } finally {
        setLoading(false);
      }
    }
    void load();
  }, []);

  const totalSystems = systems.length;
  const highRiskCount = systems.filter((s) => s.risk_tier === 'HIGH_RISK' || s.risk_tier === 'PROHIBITED').length;
  const criticalAlerts = alerts.filter((a) => a.severity === 'CRITICAL').length;
  const scores = Object.values(complianceMap).map((c) => c.compliance_score);
  const avgCompliance = scores.length ? Math.round(scores.reduce((a, b) => a + b, 0) / scores.length) : 0;

  const tierChartData = ['HIGH_RISK', 'LIMITED_RISK', 'MINIMAL_RISK', 'PROHIBITED'].map((tier) => ({
    tier: tier.replace('_', ' '),
    rawTier: tier,
    count: systems.filter((s) => s.risk_tier === tier).length,
  }));

  const complianceChartData = systems.slice(0, 6).map((s) => ({
    name: s.name.length > 22 ? s.name.slice(0, 20) + '…' : s.name,
    score: complianceMap[s.system_id]?.compliance_score ?? 0,
  }));

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Axiom Governance Command Center</h1>
          <p className="page-subtitle">
            Unified EU AI Act risk classification, explainable ML evaluation, fairness &amp; drift telemetry, and cryptographic audit dossiers.
          </p>
        </div>
        <div className="button-group">
          <Link to="/registry" className="btn btn-secondary">
            + Register System
          </Link>
          <Link to="/model-lab" className="btn">
            <IconFlask size={16} />
            Open Model Lab &amp; XAI
          </Link>
        </div>
      </div>

      {error && <div className="error-message" style={{ marginBottom: '1rem' }}>{error}</div>}

      {/* Hero Banner */}
      <div className="hero-banner">
        <div style={{ maxWidth: '720px' }}>
          <div style={{ display: 'inline-flex', alignItems: 'center', gap: '0.45rem', background: 'rgba(255,255,255,0.14)', padding: '0.25rem 0.7rem', borderRadius: '999px', fontSize: '0.76rem', fontWeight: 700, marginBottom: '0.6rem' }}>
            <IconActivity size={14} />
            <span>REAL-TIME EXPLAINABLE ML &amp; EU AI ACT RAG</span>
          </div>
          <h2 style={{ margin: '0 0 0.4rem', fontSize: '1.35rem', fontWeight: 700 }}>
            Inspect Decisions, Measure Fairness, and Verify Regulatory Compliance
          </h2>
          <p style={{ margin: 0, opacity: 0.88, fontSize: '0.9rem', lineHeight: 1.55 }}>
            Test live credit, fraud, mortgage, and conversational intent models with per-feature attributions and counterfactuals,
            detect demographic parity &amp; PSI distribution shifts, and compile SHA-256 verified audit dossiers.
          </p>
        </div>
        <div className="button-group">
          <Link to="/model-lab" className="btn" style={{ background: '#ffffff', color: '#1e3a8a' }}>
            Launch Model Lab
          </Link>
          <Link to="/qa" className="btn" style={{ background: 'rgba(255,255,255,0.15)', borderColor: 'rgba(255,255,255,0.3)' }}>
            Ask Legal RAG
          </Link>
        </div>
      </div>

      {/* KPI Strip */}
      <div className="grid-kpi">
        <div className="kpi-card">
          <span className="kpi-label">Registered Systems</span>
          <div className="kpi-value" style={{ color: '#0f172a' }}>{loading ? '—' : totalSystems}</div>
          <span className="kpi-hint">Active models in governance inventory</span>
        </div>
        <div className="kpi-card">
          <span className="kpi-label">High-Risk / Annex III</span>
          <div className="kpi-value" style={{ color: highRiskCount > 0 ? '#dc2626' : '#059669' }}>
            {loading ? '—' : highRiskCount}
          </div>
          <span className="kpi-hint">Subject to Articles 9–15 obligations</span>
        </div>
        <div className="kpi-card">
          <span className="kpi-label">Open Governance Alerts</span>
          <div className="kpi-value" style={{ color: alerts.length > 0 ? '#d97706' : '#059669' }}>
            {loading ? '—' : alerts.length}
          </div>
          <span className="kpi-hint">{criticalAlerts} critical alerts · {tasks.length} open tasks</span>
        </div>
        <div className="kpi-card">
          <span className="kpi-label">Avg. Portfolio Compliance</span>
          <div className="kpi-value" style={{ color: avgCompliance >= 80 ? '#059669' : avgCompliance >= 50 ? '#d97706' : '#dc2626' }}>
            {loading ? '—' : `${avgCompliance}%`}
          </div>
          <span className="kpi-hint">Computed from 10 live governance controls</span>
        </div>
      </div>

      {/* Charts */}
      <div className="grid-two" style={{ marginBottom: '1.5rem' }}>
        <div className="card">
          <h2 className="section-heading">Risk Tier Distribution (EU AI Act)</h2>
          <p style={{ margin: '0 0 1rem', fontSize: '0.84rem', color: 'var(--text-muted)' }}>
            Breakdown of registered AI systems by assessed statutory risk tier.
          </p>
          <div style={{ width: '100%', height: 220 }}>
            <ResponsiveContainer>
              <BarChart data={tierChartData} margin={{ top: 10, right: 16, left: -12, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="tier" tick={{ fontSize: 12, fill: '#475569' }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 12, fill: '#475569' }} />
                <Tooltip />
                <Bar dataKey="count" name="Systems" radius={[6, 6, 0, 0]}>
                  {tierChartData.map((entry) => (
                    <Cell key={entry.rawTier} fill={TIER_COLORS[entry.rawTier] ?? '#2563eb'} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card">
          <h2 className="section-heading">System Compliance Scorecards</h2>
          <p style={{ margin: '0 0 1rem', fontSize: '0.84rem', color: 'var(--text-muted)' }}>
            Live evidence-based score across documentation, monitoring, fairness, drift, alerts, and audits.
          </p>
          <div style={{ width: '100%', height: 220 }}>
            <ResponsiveContainer>
              <BarChart data={complianceChartData} layout="vertical" margin={{ top: 4, right: 20, left: 20, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis type="number" domain={[0, 100]} tick={{ fontSize: 11, fill: '#475569' }} />
                <YAxis type="category" dataKey="name" width={145} tick={{ fontSize: 11, fill: '#334155' }} />
                <Tooltip />
                <Bar dataKey="score" name="Compliance %" radius={[0, 6, 6, 0]}>
                  {complianceChartData.map((entry, idx) => (
                    <Cell
                      key={idx}
                      fill={entry.score >= 80 ? '#059669' : entry.score >= 50 ? '#d97706' : '#dc2626'}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Systems Table & Open Alerts */}
      <div className="grid-split">
        <div className="card">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.9rem' }}>
            <h2 className="section-heading" style={{ margin: 0 }}>Governed AI Inventory</h2>
            <Link to="/registry" style={{ fontSize: '0.84rem', color: 'var(--accent)', fontWeight: 600, textDecoration: 'none' }}>
              View all ({systems.length}) &rarr;
            </Link>
          </div>
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th>System</th>
                  <th>Risk Tier</th>
                  <th>Compliance</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {systems.slice(0, 6).map((system) => {
                  const comp = complianceMap[system.system_id];
                  const score = comp?.compliance_score ?? 0;
                  return (
                    <tr key={system.system_id}>
                      <td>
                        <div style={{ fontWeight: 600, color: '#0f172a' }}>{system.name}</div>
                        <div style={{ fontSize: '0.75rem', color: '#64748b' }}>
                          <code>{system.system_id}</code> · {system.owner_team}
                        </div>
                      </td>
                      <td>
                        <span className={`status-pill ${system.risk_tier}`}>{system.risk_tier}</span>
                      </td>
                      <td style={{ minWidth: '120px' }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '0.45rem' }}>
                          <div style={{ flex: 1, background: '#e2e8f0', height: '7px', borderRadius: '999px', overflow: 'hidden' }}>
                            <div
                              style={{
                                width: `${score}%`,
                                height: '100%',
                                background: score >= 80 ? '#059669' : score >= 50 ? '#d97706' : '#dc2626',
                              }}
                            />
                          </div>
                          <span style={{ fontSize: '0.8rem', fontWeight: 700 }}>{score}%</span>
                        </div>
                      </td>
                      <td>
                        <div style={{ display: 'flex', gap: '0.6rem', fontSize: '0.82rem', fontWeight: 600 }}>
                          <Link to={`/systems/${system.system_id}`} style={{ color: '#2563eb', textDecoration: 'none' }}>
                            Dossier
                          </Link>
                          <Link to={`/model-lab?system=${system.system_id}`} style={{ color: '#4f46e5', textDecoration: 'none' }}>
                            Lab
                          </Link>
                        </div>
                      </td>
                    </tr>
                  );
                })}
                {!loading && systems.length === 0 && (
                  <tr>
                    <td colSpan={4} style={{ color: '#64748b', textAlign: 'center', padding: '1.5rem' }}>
                      No systems registered yet. Visit Registry or Model Lab to initialize systems.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>

        <div className="card">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.9rem' }}>
            <h2 className="section-heading" style={{ margin: 0 }}>Recent Open Alerts</h2>
            <Link to="/monitoring" style={{ fontSize: '0.84rem', color: 'var(--accent)', fontWeight: 600, textDecoration: 'none' }}>
              Review all &rarr;
            </Link>
          </div>
          {alerts.length === 0 ? (
            <div className="explain-box" style={{ display: 'flex', alignItems: 'center', gap: '0.65rem' }}>
              <IconShieldCheck size={18} style={{ color: '#059669', flexShrink: 0 }} />
              <span>All systems are currently clear of unresolved monitoring alerts.</span>
            </div>
          ) : (
            <div style={{ display: 'grid', gap: '0.7rem' }}>
              {alerts.slice(0, 5).map((alert) => (
                <div
                  key={alert.id}
                  style={{
                    border: '1px solid var(--border)',
                    borderLeft: `4px solid ${alert.severity === 'CRITICAL' ? '#dc2626' : '#d97706'}`,
                    borderRadius: '0.65rem',
                    padding: '0.75rem 0.9rem',
                    background: '#f8fafc',
                  }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.5rem', marginBottom: '0.25rem' }}>
                    <strong style={{ fontSize: '0.88rem', display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
                      <IconAlert size={15} style={{ color: alert.severity === 'CRITICAL' ? '#dc2626' : '#d97706' }} />
                      {alert.title}
                    </strong>
                    <span className={`status-pill ${alert.severity}`}>{alert.severity}</span>
                  </div>
                  <div style={{ fontSize: '0.8rem', color: '#475569' }}>
                    {alert.description}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

export default DashboardPage;
