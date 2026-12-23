import { FormEvent, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { apiErrorMessage, deleteSystem, fetchSystems, registerSystem } from '../api/argusApi';

interface SystemSummary {
  system_id: string;
  name: string;
  version?: string;
  risk_tier: string;
  owner_team: string;
  jurisdictions: string[];
  purpose?: string;
  needs_review?: boolean;
}

function RegistryPage() {
  const [systems, setSystems] = useState<SystemSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [showForm, setShowForm] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [error, setError] = useState('');
  const [successMessage, setSuccessMessage] = useState('');

  // Filters
  const [search, setSearch] = useState('');
  const [tierFilter, setTierFilter] = useState('ALL');

  // Form State
  const [name, setName] = useState('');
  const [version, setVersion] = useState('1.0.0');
  const [purpose, setPurpose] = useState('');
  const [modelType, setModelType] = useState('gradient_boosting');
  const [outputType, setOutputType] = useState('binary_classification');
  const [ownerTeam, setOwnerTeam] = useState('');
  const [ownerEmail, setOwnerEmail] = useState('');
  const [dataSources, setDataSources] = useState('transaction_history, credit_bureau, income_data');
  const [affectedDemographics, setAffectedDemographics] = useState('age, income_band, geography');
  const [jurisdictions, setJurisdictions] = useState<string[]>(['EU']);

  function loadSystems() {
    setLoading(true);
    fetchSystems()
      .then(setSystems)
      .catch((err) => setError(apiErrorMessage(err, 'Failed to fetch registered systems.')))
      .finally(() => setLoading(false));
  }

  useEffect(() => {
    loadSystems();
  }, []);

  function handleJurisdictionToggle(jurisdiction: string) {
    if (jurisdictions.includes(jurisdiction)) {
      setJurisdictions(jurisdictions.filter((j) => j !== jurisdiction));
    } else {
      setJurisdictions([...jurisdictions, jurisdiction]);
    }
  }

  function loadSampleData() {
    setName('Commercial Credit Decisioning Engine v3.0');
    setVersion('3.0.0');
    setPurpose(
      'Evaluates corporate and retail creditworthiness, default risk probability, and loan facility pricing across EU jurisdictions using bureau records and cashflow statements.'
    );
    setModelType('gradient_boosting');
    setOutputType('binary_classification');
    setOwnerTeam('Commercial Lending & Credit Risk AI');
    setOwnerEmail('credit-governance@axiom-demo.local');
    setDataSources('core_banking_ledger, credit_bureau, corporate_financial_statements');
    setAffectedDemographics('age, income_band, geographic_region');
    setJurisdictions(['EU', 'IN']);
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (!name || !purpose || !ownerTeam) {
      setError('Please fill in all required fields.');
      return;
    }
    if (purpose.length < 20) {
      setError('Purpose description must be at least 20 characters.');
      return;
    }
    if (jurisdictions.length === 0) {
      setError('Please select at least one jurisdiction.');
      return;
    }

    setSubmitting(true);
    setError('');
    setSuccessMessage('');

    try {
      const payload = {
        name,
        version,
        purpose,
        model_type: modelType || undefined,
        output_type: outputType || undefined,
        owner_team: ownerTeam,
        owner_email: ownerEmail || undefined,
        data_sources: dataSources.split(',').map((s) => s.trim()).filter(Boolean),
        affected_demographics: affectedDemographics.split(',').map((s) => s.trim()).filter(Boolean),
        jurisdictions,
      };

      const result = await registerSystem(payload);
      setSuccessMessage(
        `Registered ${result.name} (${result.system_id}) — Assessed Risk Tier: ${result.risk_tier || 'UNCLASSIFIED'}`
      );
      setShowForm(false);
      setName('');
      setPurpose('');
      setOwnerTeam('');
      setOwnerEmail('');
      loadSystems();
    } catch (err) {
      setError(apiErrorMessage(err, 'Failed to register AI system.'));
    } finally {
      setSubmitting(false);
    }
  }

  async function handleDelete(systemId: string, sysName: string) {
    if (!window.confirm(`Archive "${sysName}" (${systemId}) from active governance inventory?`)) return;
    setDeletingId(systemId);
    setError('');
    try {
      await deleteSystem(systemId);
      setSuccessMessage(`Archived ${sysName} (${systemId}).`);
      loadSystems();
    } catch (err) {
      setError(apiErrorMessage(err, 'Failed to archive system.'));
    } finally {
      setDeletingId(null);
    }
  }

  const filtered = systems.filter((s) => {
    const matchesTier = tierFilter === 'ALL' || s.risk_tier === tierFilter;
    const q = search.trim().toLowerCase();
    const matchesSearch =
      !q ||
      s.name.toLowerCase().includes(q) ||
      s.system_id.toLowerCase().includes(q) ||
      s.owner_team.toLowerCase().includes(q);
    return matchesTier && matchesSearch;
  });

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">AI System Registry</h1>
          <p className="page-subtitle">
            Onboard AI systems with automated EU AI Act Article 5 / Annex III / Article 50 RAG screening and technical model card generation.
          </p>
        </div>
        <button
          type="button"
          className={showForm ? 'btn btn-secondary' : 'btn'}
          onClick={() => {
            setShowForm(!showForm);
            setError('');
            setSuccessMessage('');
          }}
        >
          {showForm ? 'Cancel Intake' : '+ Register New AI System'}
        </button>
      </div>

      {successMessage && <div className="success-message" style={{ marginBottom: '1rem' }}>{successMessage}</div>}
      {error && <div className="error-message" style={{ marginBottom: '1rem' }}>{error}</div>}

      {showForm && (
        <div className="card" style={{ marginBottom: '1.5rem', borderColor: '#2563eb', borderWidth: '2px' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.75rem', marginBottom: '1rem' }}>
            <div>
              <h2 className="section-heading" style={{ margin: 0 }}>New AI System Intake &amp; Statutory Screening</h2>
              <p style={{ margin: '0.25rem 0 0', fontSize: '0.84rem', color: 'var(--text-muted)' }}>
                Intake runs Registrar metadata extraction + deterministic EU AI Act vector screening (Articles 5, 6, 50, Annex III).
              </p>
            </div>
            <button type="button" className="btn btn-secondary btn-sm" onClick={loadSampleData}>
              Load Sample Spec
            </button>
          </div>

          <form onSubmit={handleSubmit}>
            <div className="grid-two">
              <div className="form-field">
                <label htmlFor="sys-name">System Name *</label>
                <input
                  id="sys-name"
                  type="text"
                  required
                  placeholder="e.g., Consumer Credit Scoring Engine v2"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                />
              </div>
              <div className="form-field">
                <label htmlFor="sys-ver">Version *</label>
                <input
                  id="sys-ver"
                  type="text"
                  required
                  placeholder="1.0.0"
                  value={version}
                  onChange={(e) => setVersion(e.target.value)}
                />
              </div>
            </div>

            <div className="form-field">
              <label htmlFor="sys-purpose">Purpose &amp; Decision Context * (min 20 characters)</label>
              <textarea
                id="sys-purpose"
                rows={3}
                required
                placeholder="Describe what decisions the system makes or influences, who is affected, and any safeguards or exclusions..."
                value={purpose}
                onChange={(e) => setPurpose(e.target.value)}
              />
            </div>

            <div className="grid-two">
              <div className="form-field">
                <label htmlFor="sys-model-type">Model Architecture</label>
                <select id="sys-model-type" value={modelType} onChange={(e) => setModelType(e.target.value)}>
                  <option value="gradient_boosting">Gradient Boosting (XGBoost / LightGBM)</option>
                  <option value="random_forest">Random Forest</option>
                  <option value="neural_network">Deep Neural Network / LLM</option>
                  <option value="nlp">Natural Language Processing</option>
                  <option value="regression">Logistic / Linear Regression</option>
                  <option value="computer_vision">Computer Vision</option>
                  <option value="rule_based">Rule Based</option>
                  <option value="other">Other</option>
                </select>
              </div>

              <div className="form-field">
                <label htmlFor="sys-output-type">Output Decision Type</label>
                <select id="sys-output-type" value={outputType} onChange={(e) => setOutputType(e.target.value)}>
                  <option value="binary_classification">Binary Classification (Approve/Decline)</option>
                  <option value="multiclass">Multiclass Classification</option>
                  <option value="regression">Continuous Score (Regression)</option>
                  <option value="ranking">Ranking / Prioritization</option>
                  <option value="generation">Generative Output</option>
                  <option value="other">Other</option>
                </select>
              </div>
            </div>

            <div className="grid-two">
              <div className="form-field">
                <label htmlFor="sys-owner-team">Owner Team *</label>
                <input
                  id="sys-owner-team"
                  type="text"
                  required
                  placeholder="e.g., Retail Credit Engineering"
                  value={ownerTeam}
                  onChange={(e) => setOwnerTeam(e.target.value)}
                />
              </div>
              <div className="form-field">
                <label htmlFor="sys-owner-email">Owner Email</label>
                <input
                  id="sys-owner-email"
                  type="email"
                  placeholder="e.g., governance@bank.local"
                  value={ownerEmail}
                  onChange={(e) => setOwnerEmail(e.target.value)}
                />
              </div>
            </div>

            <div className="grid-two">
              <div className="form-field">
                <label htmlFor="sys-data-sources">Data Sources (comma-separated)</label>
                <input
                  id="sys-data-sources"
                  type="text"
                  value={dataSources}
                  onChange={(e) => setDataSources(e.target.value)}
                />
              </div>
              <div className="form-field">
                <label htmlFor="sys-demographics">Affected Sensitive Groups (comma-separated)</label>
                <input
                  id="sys-demographics"
                  type="text"
                  value={affectedDemographics}
                  onChange={(e) => setAffectedDemographics(e.target.value)}
                />
              </div>
            </div>

            <div className="form-field">
              <label>Applicable Regulatory Jurisdictions *</label>
              <div style={{ display: 'flex', gap: '1.5rem', flexWrap: 'wrap', paddingTop: '0.25rem' }}>
                <label style={{ display: 'flex', alignItems: 'center', gap: '0.45rem', cursor: 'pointer', fontWeight: 500 }}>
                  <input
                    type="checkbox"
                    style={{ width: 'auto' }}
                    checked={jurisdictions.includes('EU')}
                    onChange={() => handleJurisdictionToggle('EU')}
                  />
                  <span>EU (EU AI Act 2024/1689 — Indexed RAG)</span>
                </label>
                <label style={{ display: 'flex', alignItems: 'center', gap: '0.45rem', cursor: 'pointer', fontWeight: 500 }}>
                  <input
                    type="checkbox"
                    style={{ width: 'auto' }}
                    checked={jurisdictions.includes('IN')}
                    onChange={() => handleJurisdictionToggle('IN')}
                  />
                  <span>IN (RBI — No Corpus Indexed Yet)</span>
                </label>
              </div>
            </div>

            <button type="submit" className="btn" disabled={submitting} style={{ width: '100%' }}>
              {submitting ? 'Running Intake & EU AI Act Screening...' : 'Register & Classify System'}
            </button>
          </form>
        </div>
      )}

      <div className="card">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.85rem', marginBottom: '1rem' }}>
          <h2 className="section-heading" style={{ margin: 0 }}>
            Registered AI Systems ({filtered.length} of {systems.length})
          </h2>
          <div style={{ display: 'flex', gap: '0.65rem', flexWrap: 'wrap', alignItems: 'center' }}>
            <input
              type="search"
              placeholder="Search name, ID, owner..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              style={{
                padding: '0.45rem 0.75rem',
                borderRadius: '0.55rem',
                border: '1px solid var(--border-strong)',
                fontSize: '0.85rem',
                minWidth: '210px',
              }}
            />
            <select
              value={tierFilter}
              onChange={(e) => setTierFilter(e.target.value)}
              style={{
                padding: '0.45rem 0.75rem',
                borderRadius: '0.55rem',
                border: '1px solid var(--border-strong)',
                fontSize: '0.85rem',
              }}
            >
              <option value="ALL">All Risk Tiers</option>
              <option value="PROHIBITED">PROHIBITED</option>
              <option value="HIGH_RISK">HIGH_RISK</option>
              <option value="LIMITED_RISK">LIMITED_RISK</option>
              <option value="MINIMAL_RISK">MINIMAL_RISK</option>
            </select>
          </div>
        </div>

        {loading ? (
          <p style={{ color: 'var(--text-muted)' }}>Loading registered systems...</p>
        ) : filtered.length === 0 ? (
          <p style={{ color: 'var(--text-muted)' }}>No matching AI systems found.</p>
        ) : (
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th>System</th>
                  <th>Risk Tier</th>
                  <th>Review Status</th>
                  <th>Owner Team</th>
                  <th>Jurisdictions</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((system) => (
                  <tr key={system.system_id}>
                    <td>
                      <Link
                        to={`/systems/${system.system_id}`}
                        style={{ fontWeight: 700, color: '#2563eb', textDecoration: 'none' }}
                      >
                        {system.name}
                      </Link>
                      <div style={{ fontSize: '0.76rem', color: '#64748b' }}>
                        <code>{system.system_id}</code> · v{system.version || '1.0.0'}
                      </div>
                    </td>
                    <td>
                      <span className={`status-pill ${system.risk_tier}`}>{system.risk_tier || 'UNCLASSIFIED'}</span>
                    </td>
                    <td>
                      <span className={`status-pill ${system.needs_review ? 'WARNING' : 'RESOLVED'}`}>
                        {system.needs_review ? 'Needs Review' : 'Verified'}
                      </span>
                    </td>
                    <td>{system.owner_team}</td>
                    <td>{system.jurisdictions.join(', ')}</td>
                    <td>
                      <div style={{ display: 'flex', gap: '0.45rem', flexWrap: 'wrap' }}>
                        <Link to={`/systems/${system.system_id}`} className="btn btn-secondary btn-sm">
                          Inspect
                        </Link>
                        <Link to={`/model-lab?system=${system.system_id}`} className="btn btn-secondary btn-sm">
                          Model Lab
                        </Link>
                        <button
                          type="button"
                          className="btn btn-danger btn-sm"
                          disabled={deletingId === system.system_id}
                          onClick={() => void handleDelete(system.system_id, system.name)}
                        >
                          {deletingId === system.system_id ? '...' : 'Archive'}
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
    </div>
  );
}

export default RegistryPage;
