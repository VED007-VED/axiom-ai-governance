import { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  apiErrorMessage,
  fetchModelInfo,
  fetchSystems,
  resetDemo,
  retrainDemoModel,
  runBatchEvaluation,
  runPrediction,
  submitCustomEvaluation,
} from '../api/argusApi';
import { IconAlert, IconCheck, IconFlask } from '../components/Icons';

interface ContributionItem {
  feature: string;
  value: number;
  baseline_median: number;
  z_score?: number;
  contribution: number;
  direction: string;
  is_protected?: boolean;
  explanation: string;
}

interface PredictionOutput {
  domain: string;
  prediction: number;
  prediction_label: string;
  default_probability: number;
  confidence: number;
  risk_band: string;
  class_probabilities?: Array<{ label: string; probability: number }>;
  feature_contributions: ContributionItem[];
  counterfactuals: string[];
  model_type: string;
  model_hash: string;
  disclaimer: string;
}

interface BatchEvalOutput {
  evaluation: {
    system_id: string;
    summary: string;
    alerts_created: number;
    group_metrics?: Array<{
      group: string;
      count: number;
      positive_prediction_rate: number;
      actual_positive_rate: number;
      true_positive_rate: number;
      false_positive_rate: number;
    }>;
    drift_details?: Array<{
      feature: string;
      psi: number;
      ref_mean: number;
      curr_mean: number;
      ref_median: number;
      curr_median: number;
      bins: Array<{ bucket: string; reference_pct: number; current_pct: number }>;
    }>;
    snapshot?: {
      demographic_parity_diff: number;
      equalized_odds_diff: number;
      psi_score: number;
      sample_size: number;
      drifted_features: string[];
      metrics_detail?: { psi_per_feature?: Record<string, number> };
    };
    violations: Array<{
      metric: string;
      value: number;
      threshold: number;
      severity: string;
      regulatory_reference: string;
    }>;
  };
}

export default function ModelLabPage() {
  const [searchParams] = useSearchParams();
  const initialSystemParam = searchParams.get('system') || '';

  const [modelInfo, setModelInfo] = useState<any>(null);
  const [systems, setSystems] = useState<Array<{ system_id: string; name: string }>>([]);
  const [selectedSystemId, setSelectedSystemId] = useState<string>(initialSystemParam);
  const [domainOverride, setDomainOverride] = useState<string>('');
  const [loading, setLoading] = useState<boolean>(true);
  const [loadingModelInfo, setLoadingModelInfo] = useState<boolean>(false);
  const [error, setError] = useState<string>('');
  const [successMsg, setSuccessMsg] = useState<string>('');

  // Single inference state
  const [formData, setFormData] = useState<Record<string, any>>({});
  const [predicting, setPredicting] = useState<boolean>(false);
  const [predictionResult, setPredictionResult] = useState<PredictionOutput | null>(null);

  // Batch evaluation state
  const [nSamples, setNSamples] = useState<number>(1000);
  const [driftMagnitude, setDriftMagnitude] = useState<number>(0.45);
  const [evaluating, setEvaluating] = useState<boolean>(false);
  const [evalResult, setEvalResult] = useState<BatchEvalOutput | null>(null);
  const [selectedDriftFeatureIdx, setSelectedDriftFeatureIdx] = useState<number>(0);

  // Custom batch evaluation
  const [showCustomBatch, setShowCustomBatch] = useState<boolean>(false);
  const [customJson, setCustomJson] = useState<string>('');

  // Maintenance actions
  const [resetting, setResetting] = useState<boolean>(false);
  const [retraining, setRetraining] = useState<boolean>(false);

  useEffect(() => {
    async function loadInitial() {
      try {
        setLoading(true);
        const sysList = await fetchSystems();
        setSystems(sysList);
        let targetId = initialSystemParam;
        if (!targetId) {
          const creditSys = sysList.find(
            (s: { name: string }) => s.name.toLowerCase().includes('credit')
          );
          targetId = creditSys?.system_id ?? sysList[0]?.system_id ?? '';
        }
        setSelectedSystemId(targetId);
        const info = await fetchModelInfo(targetId || undefined);
        setModelInfo(info);
        setFormData(info.feature_defaults || {});
      } catch (err) {
        setError(apiErrorMessage(err, 'Failed to connect to Model Lab backend.'));
      } finally {
        setLoading(false);
      }
    }
    void loadInitial();
  }, [initialSystemParam]);

  useEffect(() => {
    if (!selectedSystemId) return;
    let active = true;
    async function refreshModel() {
      try {
        setLoadingModelInfo(true);
        setError('');
        const info = await fetchModelInfo(selectedSystemId, domainOverride || undefined);
        if (!active) return;
        setModelInfo(info);
        setFormData(info.feature_defaults || {});
        setPredictionResult(null);
      } catch (err) {
        if (active) setError(apiErrorMessage(err, 'Failed to load model specifications.'));
      } finally {
        if (active) setLoadingModelInfo(false);
      }
    }
    void refreshModel();
    return () => {
      active = false;
    };
  }, [selectedSystemId, domainOverride]);

  const activeDomain: string | null = modelInfo?.domain ?? (domainOverride || null);
  const hasModel = Boolean(modelInfo?.has_local_model && activeDomain);
  const isTextModel = activeDomain === 'nlp_intent';

  const handleFieldChange = (field: string, value: string) => {
    if (field === 'input_text') {
      setFormData((prev) => ({ ...prev, input_text: value }));
      return;
    }
    const parsed = parseFloat(value);
    setFormData((prev) => ({ ...prev, [field]: Number.isNaN(parsed) ? 0 : parsed }));
  };

  const applyPreset = (preset: any) => {
    if (preset.text) {
      setFormData({ input_text: preset.text });
    } else if (preset.values) {
      setFormData({ ...preset.values });
    }
    setPredictionResult(null);
  };

  const handleRunPrediction = async () => {
    if (!activeDomain) return;
    try {
      setPredicting(true);
      setError('');
      const res = await runPrediction({
        domain: activeDomain,
        system_id: selectedSystemId,
        features: formData,
      });
      setPredictionResult(res);
    } catch (err) {
      setError(apiErrorMessage(err, 'Inference execution failed.'));
    } finally {
      setPredicting(false);
    }
  };

  const handleRunBatchEvaluation = async () => {
    if (!selectedSystemId) return;
    try {
      setEvaluating(true);
      setError('');
      setSuccessMsg('');
      const res = await runBatchEvaluation(
        selectedSystemId,
        nSamples,
        driftMagnitude,
        domainOverride || activeDomain || undefined
      );
      setEvalResult(res);
      setSelectedDriftFeatureIdx(0);
      setSuccessMsg(
        `Evaluated ${nSamples} samples with trained ${activeDomain || 'model'} engine. Snapshot saved and ${res.evaluation?.alerts_created ?? 0} alert(s) logged.`
      );
    } catch (err) {
      setError(apiErrorMessage(err, 'Batch evaluation failed.'));
    } finally {
      setEvaluating(false);
    }
  };

  const handleRunCustomBatch = async () => {
    if (!selectedSystemId || !customJson.trim()) return;
    try {
      setEvaluating(true);
      setError('');
      const parsed = JSON.parse(customJson);
      const res = await submitCustomEvaluation({ ...parsed, system_id: selectedSystemId });
      setEvalResult({ evaluation: res });
      setSuccessMsg(`Custom evaluation persisted for ${selectedSystemId}.`);
    } catch (err) {
      setError(err instanceof SyntaxError ? 'Invalid JSON payload.' : apiErrorMessage(err, 'Custom evaluation failed.'));
    } finally {
      setEvaluating(false);
    }
  };

  const handleRetrain = async () => {
    if (!activeDomain) return;
    try {
      setRetraining(true);
      setError('');
      await retrainDemoModel(activeDomain);
      const updated = await fetchModelInfo(selectedSystemId, domainOverride || undefined);
      setModelInfo(updated);
      setSuccessMsg(`Re-trained ${updated.model_type} (${activeDomain}) cleanly on CPU.`);
    } catch (err) {
      setError(apiErrorMessage(err, 'Model retrain failed.'));
    } finally {
      setRetraining(false);
    }
  };

  const handleResetDemo = async () => {
    try {
      setResetting(true);
      setError('');
      setSuccessMsg('');
      const res = await resetDemo();
      const sysList = await fetchSystems();
      setSystems(sysList);
      if (res.system_id) setSelectedSystemId(res.system_id);
      if (res.evaluation) setEvalResult({ evaluation: res.evaluation });
      setSuccessMsg(res.message || 'Reference portfolio and evaluations refreshed.');
    } catch (err) {
      setError(apiErrorMessage(err, 'Portfolio initialization failed.'));
    } finally {
      setResetting(false);
    }
  };

  if (loading) {
    return (
      <div>
        <div className="page-header">
          <h1 className="page-title">Model Lab &amp; Explainability</h1>
        </div>
        <div className="card">Loading trained scikit-learn models and registry lineage...</div>
      </div>
    );
  }

  const driftDetails = evalResult?.evaluation?.drift_details || [];
  const activeDriftChart = driftDetails[selectedDriftFeatureIdx] || driftDetails[0] || null;
  const psiPerFeature =
    evalResult?.evaluation?.snapshot?.metrics_detail?.psi_per_feature ||
    Object.fromEntries(driftDetails.map((d) => [d.feature, d.psi]));

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Model Lab &amp; Explainable Evaluation</h1>
          <p className="page-subtitle">
            Execute real CPU-trained scikit-learn models across domains, inspect per-feature attributions &amp; counterfactuals, and audit fairness &amp; PSI drift.
          </p>
        </div>
        <div className="button-group">
          {hasModel && (
            <button type="button" className="btn btn-secondary" disabled={retraining} onClick={() => void handleRetrain()}>
              {retraining ? 'Retraining...' : 'Retrain Active Model'}
            </button>
          )}
          <button type="button" className="btn btn-emerald" disabled={resetting} onClick={() => void handleResetDemo()}>
            {resetting ? 'Initializing...' : 'Seed / Verify Portfolio'}
          </button>
        </div>
      </div>

      {modelInfo?.disclaimer && (
        <div className="notice-banner" style={{ marginBottom: '1.25rem', display: 'flex', gap: '0.65rem', alignItems: 'center' }}>
          <IconAlert size={18} style={{ flexShrink: 0 }} />
          <div>
            <strong>Sandbox Governance Notice:</strong> {modelInfo.disclaimer}
          </div>
        </div>
      )}

      {error && <div className="error-message" style={{ marginBottom: '1.25rem' }}>{error}</div>}
      {successMsg && <div className="success-message" style={{ marginBottom: '1.25rem' }}>{successMsg}</div>}

      {/* System Selector + Real Model Metadata */}
      {modelInfo && (
        <div className="card" style={{ marginBottom: '1.5rem', position: 'relative' }}>
          {loadingModelInfo && (
            <div
              style={{
                position: 'absolute',
                inset: 0,
                background: 'rgba(255,255,255,0.78)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                zIndex: 10,
                borderRadius: '1rem',
                fontWeight: 700,
                color: '#2563eb',
              }}
            >
              Loading real model artifact and registry telemetry...
            </div>
          )}

          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: '1rem', marginBottom: '1rem' }}>
            <div>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap', marginBottom: '0.35rem' }}>
                <h2 className="section-heading" style={{ margin: 0 }}>
                  {modelInfo.system_name || modelInfo.display_name}
                </h2>
                {modelInfo.risk_tier && <span className={`status-pill ${modelInfo.risk_tier}`}>{modelInfo.risk_tier}</span>}
                {modelInfo.compliance_score !== undefined && (
                  <span className={`status-pill ${modelInfo.compliance_score >= 80 ? 'RESOLVED' : modelInfo.compliance_score >= 50 ? 'WARNING' : 'CRITICAL'}`}>
                    Compliance: {modelInfo.compliance_score}/100
                  </span>
                )}
              </div>
              <div style={{ fontSize: '0.84rem', color: 'var(--text-muted)' }}>
                Architecture: <strong>{modelInfo.model_type}</strong> · Framework: <strong>{modelInfo.framework}</strong>
                {modelInfo.owner_team ? ` · Owner: ${modelInfo.owner_team}` : ''}
              </div>
            </div>

            <div style={{ display: 'flex', gap: '0.6rem', flexWrap: 'wrap', alignItems: 'center' }}>
              <select
                aria-label="Select AI System"
                value={selectedSystemId}
                onChange={(e) => {
                  setDomainOverride('');
                  setSelectedSystemId(e.target.value);
                }}
                style={{ padding: '0.48rem 0.75rem', borderRadius: '0.55rem', border: '1px solid var(--border-strong)', fontSize: '0.86rem', minWidth: '240px' }}
              >
                {systems.map((s) => (
                  <option key={s.system_id} value={s.system_id}>
                    {s.name} ({s.system_id})
                  </option>
                ))}
              </select>

              <select
                aria-label="Adapter Override"
                value={domainOverride || modelInfo.domain || ''}
                onChange={(e) => setDomainOverride(e.target.value)}
                style={{ padding: '0.48rem 0.75rem', borderRadius: '0.55rem', border: '1px solid var(--border-strong)', fontSize: '0.86rem' }}
              >
                <option value="">Auto-detect engine</option>
                {(modelInfo.available_domains || []).map((d: any) => (
                  <option key={d.domain} value={d.domain}>
                    Engine: {d.display_name}
                  </option>
                ))}
              </select>

              {selectedSystemId && (
                <Link to={`/systems/${selectedSystemId}`} className="btn btn-secondary btn-sm">
                  View Dossier &rarr;
                </Link>
              )}
            </div>
          </div>

          {hasModel ? (
            <>
              <div className="grid-kpi" style={{ marginBottom: '1rem' }}>
                <div className="kpi-card" style={{ background: '#f8fafc', boxShadow: 'none' }}>
                  <span className="kpi-label">{isTextModel ? 'OVR ROC-AUC' : 'Held-Out Test ROC-AUC'}</span>
                  <div className="kpi-value" style={{ fontSize: '1.5rem', color: '#2563eb' }}>
                    {modelInfo.training_metrics?.test_auc?.toFixed(4) ?? '—'}
                  </div>
                  <span className="kpi-hint">Train AUC: {modelInfo.training_metrics?.train_auc?.toFixed(4) ?? '—'}</span>
                </div>
                <div className="kpi-card" style={{ background: '#f8fafc', boxShadow: 'none' }}>
                  <span className="kpi-label">Test Accuracy &amp; F1</span>
                  <div className="kpi-value" style={{ fontSize: '1.5rem', color: '#059669' }}>
                    {modelInfo.training_metrics?.test_accuracy
                      ? `${(modelInfo.training_metrics.test_accuracy * 100).toFixed(1)}%`
                      : '—'}
                  </div>
                  <span className="kpi-hint">
                    F1: {modelInfo.training_metrics?.test_f1?.toFixed(3) ?? '—'} · Precision:{' '}
                    {modelInfo.training_metrics?.test_precision?.toFixed(3) ?? '—'}
                  </span>
                </div>
                <div className="kpi-card" style={{ background: '#f8fafc', boxShadow: 'none' }}>
                  <span className="kpi-label">Train / Test Split</span>
                  <div className="kpi-value" style={{ fontSize: '1.5rem', color: '#0f172a' }}>
                    {modelInfo.training_metrics?.training_samples?.toLocaleString() ?? '—'}
                  </div>
                  <span className="kpi-hint">
                    Held-out test: {modelInfo.training_metrics?.test_samples?.toLocaleString() ?? '—'} rows
                  </span>
                </div>
                <div className="kpi-card" style={{ background: '#f8fafc', boxShadow: 'none' }}>
                  <span className="kpi-label">Artifact SHA-256</span>
                  <div style={{ fontSize: '0.84rem', fontFamily: 'var(--font-mono)', fontWeight: 700, color: '#334155', marginTop: '0.25rem' }} title={modelInfo.model_hash}>
                    {modelInfo.model_hash ? `${modelInfo.model_hash.slice(0, 18)}...` : '—'}
                  </div>
                  <span className="kpi-hint">Computed directly from saved .pkl</span>
                </div>
              </div>

              <div className="grid-two">
                <div>
                  <h3 style={{ fontSize: '0.88rem', fontWeight: 700, margin: '0 0 0.6rem', color: '#334155' }}>
                    {isTextModel ? 'Top Learned Vocabulary Weights' : 'Global Model Feature Importances'}
                  </h3>
                  <div style={{ display: 'grid', gap: '0.45rem' }}>
                    {Object.entries(modelInfo.feature_importances || {})
                      .sort(([, a], [, b]) => Number(b) - Number(a))
                      .slice(0, 6)
                      .map(([name, imp]) => (
                        <div key={name} style={{ fontSize: '0.8rem' }}>
                          <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.18rem' }}>
                            <span style={{ fontWeight: 600, color: '#1e293b' }}>{name}</span>
                            <span style={{ color: '#64748b' }}>{(Number(imp) * 100).toFixed(1)}%</span>
                          </div>
                          <div style={{ background: '#e2e8f0', borderRadius: '999px', height: '6px', overflow: 'hidden' }}>
                            <div style={{ width: `${Math.min(100, Number(imp) * 100 * 2.4)}%`, height: '100%', background: '#2563eb' }} />
                          </div>
                        </div>
                      ))}
                  </div>
                </div>

                {modelInfo.training_metrics?.confusion_matrix && modelInfo.training_metrics.confusion_matrix.length === 2 && (
                  <div>
                    <h3 style={{ fontSize: '0.88rem', fontWeight: 700, margin: '0 0 0.6rem', color: '#334155' }}>
                      Held-Out Test Confusion Matrix ({modelInfo.training_metrics.test_samples} samples)
                    </h3>
                    <div className="table-wrap">
                      <table className="table" style={{ fontSize: '0.82rem' }}>
                        <thead>
                          <tr>
                            <th>Actual \ Predicted</th>
                            <th>{modelInfo.training_metrics.class_labels?.[0] ?? 'Negative'}</th>
                            <th>{modelInfo.training_metrics.class_labels?.[1] ?? 'Positive'}</th>
                          </tr>
                        </thead>
                        <tbody>
                          <tr>
                            <td><strong>{modelInfo.training_metrics.class_labels?.[0] ?? 'Negative'}</strong></td>
                            <td style={{ background: '#ecfdf5', fontWeight: 700 }}>{modelInfo.training_metrics.confusion_matrix[0][0]}</td>
                            <td style={{ background: '#fef2f2' }}>{modelInfo.training_metrics.confusion_matrix[0][1]}</td>
                          </tr>
                          <tr>
                            <td><strong>{modelInfo.training_metrics.class_labels?.[1] ?? 'Positive'}</strong></td>
                            <td style={{ background: '#fef2f2' }}>{modelInfo.training_metrics.confusion_matrix[1][0]}</td>
                            <td style={{ background: '#ecfdf5', fontWeight: 700 }}>{modelInfo.training_metrics.confusion_matrix[1][1]}</td>
                          </tr>
                        </tbody>
                      </table>
                    </div>
                  </div>
                )}
              </div>
            </>
          ) : (
            <div className="explain-box">
              <strong>Custom External Model:</strong> No local scikit-learn binary is attached to <em>{modelInfo.system_name}</em>.
              Select a benchmark adapter above to test predictions/explainability, or submit real batch evaluation JSON below.
            </div>
          )}
        </div>
      )}

      {/* Main Two-Column Lab: Inference + XAI (Left) | Cohort Fairness & Drift (Right) */}
      <div className="grid-two" style={{ alignItems: 'start' }}>
        {/* Left: Inference & Explainability */}
        <div className="card">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.5rem', gap: '0.5rem', flexWrap: 'wrap' }}>
            <h2 className="section-heading" style={{ margin: 0, display: 'flex', alignItems: 'center', gap: '0.45rem' }}>
              <IconFlask size={18} style={{ color: '#2563eb' }} />
              1. Live Inference &amp; Local Explainability
            </h2>
            {hasModel && (
              <span className="status-pill RESOLVED">Active: {modelInfo.display_name}</span>
            )}
          </div>
          <p style={{ fontSize: '0.84rem', color: 'var(--text-muted)', marginTop: 0, marginBottom: '1rem' }}>
            {isTextModel
              ? 'Enter a natural language customer message to classify banking intent and inspect token log-odds contributions.'
              : 'Modify input variables or load a scenario preset to inspect real-time probability, local feature drivers, and counterfactual fixes.'}
          </p>

          {hasModel && (
            <>
              {/* Presets */}
              <div style={{ marginBottom: '1rem' }}>
                <div style={{ fontSize: '0.78rem', fontWeight: 700, color: '#475569', marginBottom: '0.4rem', textTransform: 'uppercase' }}>
                  Scenario Presets
                </div>
                <div className="button-group">
                  {Object.entries(modelInfo.presets || {}).map(([key, preset]: [string, any]) => (
                    <button
                      key={key}
                      type="button"
                      className="btn btn-secondary btn-sm"
                      title={preset.desc}
                      onClick={() => applyPreset(preset)}
                    >
                      {preset.label}
                    </button>
                  ))}
                </div>
              </div>

              {/* Inputs */}
              {isTextModel ? (
                <div className="form-field">
                  <label htmlFor="nlp-input">Customer Message</label>
                  <textarea
                    id="nlp-input"
                    rows={3}
                    value={formData.input_text ?? ''}
                    onChange={(e) => handleFieldChange('input_text', e.target.value)}
                  />
                </div>
              ) : (
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, minmax(0, 1fr))', gap: '0.75rem', marginBottom: '1rem' }}>
                  {(modelInfo.feature_names || []).map((name: string) => (
                    <div key={name} className="form-field" style={{ marginBottom: 0 }}>
                      <label htmlFor={`feat-${name}`} title={modelInfo.feature_descriptions?.[name]} style={{ fontSize: '0.76rem' }}>
                        {name}
                      </label>
                      <input
                        id={`feat-${name}`}
                        type="number"
                        step={name.includes('Ratio') || name.includes('Utilization') || name.includes('Score') || name.includes('Deviation') ? '0.01' : '1'}
                        value={formData[name] ?? 0}
                        onChange={(e) => handleFieldChange(name, e.target.value)}
                        style={{ padding: '0.48rem 0.65rem', fontSize: '0.86rem' }}
                      />
                    </div>
                  ))}
                </div>
              )}

              <button
                type="button"
                className="btn"
                style={{ width: '100%' }}
                disabled={predicting}
                onClick={() => void handleRunPrediction()}
              >
                {predicting ? 'Scoring & Computing Feature Attributions...' : 'Run Prediction & Explain Decision'}
              </button>
            </>
          )}

          {predictionResult && (
            <div style={{ marginTop: '1.25rem', display: 'grid', gap: '1rem' }}>
              <div
                style={{
                  padding: '1.1rem',
                  borderRadius: '0.75rem',
                  border: '1px solid',
                  borderColor: predictionResult.prediction === 1 && !isTextModel ? '#fca5a5' : '#93c5fd',
                  background: predictionResult.prediction === 1 && !isTextModel ? '#fef2f2' : '#eff6ff',
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.65rem' }}>
                  <div>
                    <div style={{ fontSize: '0.72rem', fontWeight: 700, color: '#64748b', textTransform: 'uppercase' }}>
                      Predicted Outcome
                    </div>
                    <div
                      style={{
                        fontSize: '1.35rem',
                        fontWeight: 800,
                        color: predictionResult.prediction === 1 && !isTextModel ? '#dc2626' : '#1e3a8a',
                      }}
                    >
                      {predictionResult.prediction_label}
                    </div>
                  </div>
                  <span className={`status-pill ${predictionResult.risk_band.includes('HIGH') ? 'CRITICAL' : predictionResult.risk_band === 'MEDIUM' ? 'WARNING' : 'RESOLVED'}`}>
                    {predictionResult.risk_band}
                  </span>
                </div>

                <div style={{ marginBottom: '0.5rem' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.84rem', marginBottom: '0.25rem' }}>
                    <span>{isTextModel ? 'Top Intent Confidence' : 'Predicted Risk Probability'}</span>
                    <strong>{(predictionResult.default_probability * 100).toFixed(2)}%</strong>
                  </div>
                  <div style={{ background: '#dbeafe', borderRadius: '999px', height: '9px', overflow: 'hidden' }}>
                    <div
                      style={{
                        width: `${Math.min(100, predictionResult.default_probability * 100)}%`,
                        height: '100%',
                        background: !isTextModel && predictionResult.default_probability > 0.5 ? '#dc2626' : '#2563eb',
                      }}
                    />
                  </div>
                </div>

                <div style={{ fontSize: '0.75rem', color: '#475569', display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: '0.5rem' }}>
                  <span>Model: {predictionResult.model_type}</span>
                  <code>SHA: {predictionResult.model_hash}</code>
                </div>
              </div>

              {/* Class probabilities for NLP */}
              {predictionResult.class_probabilities && (
                <div>
                  <h3 style={{ fontSize: '0.88rem', fontWeight: 700, margin: '0 0 0.5rem' }}>Intent Probability Distribution</h3>
                  <div style={{ display: 'grid', gap: '0.4rem' }}>
                    {predictionResult.class_probabilities.map((cp) => (
                      <div key={cp.label} style={{ fontSize: '0.8rem' }}>
                        <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                          <span>{cp.label}</span>
                          <strong>{(cp.probability * 100).toFixed(1)}%</strong>
                        </div>
                        <div style={{ background: '#e2e8f0', borderRadius: '999px', height: '6px', overflow: 'hidden' }}>
                          <div style={{ width: `${cp.probability * 100}%`, height: '100%', background: '#4f46e5' }} />
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Feature Attribution Chart */}
              <div>
                <h3 style={{ fontSize: '0.88rem', fontWeight: 700, margin: '0 0 0.35rem' }}>
                  Why This Prediction? (Local Feature Attributions)
                </h3>
                <p style={{ margin: '0 0 0.6rem', fontSize: '0.78rem', color: 'var(--text-muted)' }}>
                  {isTextModel
                    ? 'Exact TF-IDF × LogisticRegression log-odds contribution per token.'
                    : 'Probability shift (percentage points) comparing each feature against its training median.'}
                </p>
                <div style={{ width: '100%', height: 230 }}>
                  <ResponsiveContainer>
                    <BarChart
                      data={predictionResult.feature_contributions.slice(0, 7).map((c) => ({
                        feature: c.feature.length > 20 ? c.feature.slice(0, 18) + '…' : c.feature,
                        impact: isTextModel ? c.contribution : Number((c.contribution * 100).toFixed(2)),
                      }))}
                      layout="vertical"
                      margin={{ top: 4, right: 20, left: 20, bottom: 4 }}
                    >
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis type="number" tick={{ fontSize: 11 }} />
                      <YAxis type="category" dataKey="feature" width={145} tick={{ fontSize: 11 }} />
                      <ReferenceLine x={0} stroke="#64748b" />
                      <Tooltip />
                      <Bar dataKey="impact" name={isTextModel ? 'Log-Odds' : 'Risk Shift (pp)'} radius={[4, 4, 4, 4]}>
                        {predictionResult.feature_contributions.slice(0, 7).map((entry, idx) => (
                          <Cell key={idx} fill={entry.contribution >= 0 ? (isTextModel ? '#2563eb' : '#dc2626') : '#059669'} />
                        ))}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>

              {/* Counterfactuals & Plain-English Drivers */}
              <div className="explain-box">
                <strong style={{ display: 'block', marginBottom: '0.4rem', color: '#0f172a' }}>
                  Decision Drivers &amp; Actionable Counterfactuals
                </strong>
                <ul style={{ margin: 0, paddingLeft: '1.15rem', display: 'grid', gap: '0.3rem' }}>
                  {predictionResult.feature_contributions.slice(0, 3).map((c, idx) => (
                    <li key={idx}>{c.explanation}</li>
                  ))}
                  {predictionResult.counterfactuals.map((cf, idx) => (
                    <li key={`cf-${idx}`} style={{ color: '#1e40af', fontWeight: 600 }}>
                      {cf}
                    </li>
                  ))}
                </ul>
              </div>
            </div>
          )}
        </div>

        {/* Right: Cohort Fairness & PSI Drift Evaluation */}
        <div className="card">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.5rem', gap: '0.5rem', flexWrap: 'wrap' }}>
            <h2 className="section-heading" style={{ margin: 0 }}>
              2. Cohort Fairness &amp; PSI Drift Audit
            </h2>
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => setShowCustomBatch((v) => !v)}
            >
              {showCustomBatch ? 'Use Sandbox Cohort' : 'Submit Custom Batch JSON'}
            </button>
          </div>

          {!showCustomBatch ? (
            <>
              <p style={{ fontSize: '0.84rem', color: 'var(--text-muted)', marginTop: 0, marginBottom: '1.1rem' }}>
                Score a synthetic cohort using the real trained model, measure per-group Demographic Parity &amp; Equalized Odds, compute quantile PSI drift, and log threshold breaches.
              </p>

              <div style={{ display: 'grid', gap: '1rem', marginBottom: '1.2rem' }}>
                <div>
                  <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.84rem', fontWeight: 600, marginBottom: '0.3rem' }}>
                    <span>Cohort Sample Size</span>
                    <span style={{ color: '#2563eb' }}>{nSamples.toLocaleString()} samples</span>
                  </div>
                  <input
                    type="range"
                    min="200"
                    max="3000"
                    step="100"
                    value={nSamples}
                    onChange={(e) => setNSamples(parseInt(e.target.value, 10))}
                    style={{ width: '100%' }}
                  />
                </div>

                <div>
                  <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.84rem', fontWeight: 600, marginBottom: '0.3rem' }}>
                    <span>Distribution Shift / Stress Magnitude</span>
                    <span style={{ color: driftMagnitude > 0.3 ? '#dc2626' : '#059669' }}>
                      {(driftMagnitude * 100).toFixed(0)}% Shift
                    </span>
                  </div>
                  <input
                    type="range"
                    min="0.0"
                    max="0.9"
                    step="0.05"
                    value={driftMagnitude}
                    onChange={(e) => setDriftMagnitude(parseFloat(e.target.value))}
                    style={{ width: '100%' }}
                  />
                </div>
              </div>

              <button
                type="button"
                className="btn btn-indigo"
                style={{ width: '100%' }}
                disabled={evaluating || !selectedSystemId}
                onClick={() => void handleRunBatchEvaluation()}
              >
                {evaluating ? 'Running Batch Scoring & Fairlearn Audit...' : 'Run Cohort Fairness & Drift Evaluation'}
              </button>
            </>
          ) : (
            <div>
              <p style={{ fontSize: '0.84rem', color: 'var(--text-muted)', marginTop: 0 }}>
                Paste an evaluation JSON payload (`y_true`, `y_pred`, `y_proba`, `sensitive_feature_name`, `sensitive_feature_values`, `reference_data`, `current_data`) to score and persist directly.
              </p>
              <div className="form-field">
                <textarea
                  rows={6}
                  placeholder='{"y_true":[0,1,0,1],"y_pred":[0,1,1,1],"y_proba":[0.1,0.9,0.6,0.8],"sensitive_feature_name":"group","sensitive_feature_values":["A","A","B","B"],"reference_data":[{"x":1}],"current_data":[{"x":2}]}'
                  value={customJson}
                  onChange={(e) => setCustomJson(e.target.value)}
                  style={{ fontFamily: 'var(--font-mono)', fontSize: '0.78rem' }}
                />
              </div>
              <button type="button" className="btn btn-indigo" disabled={evaluating} onClick={() => void handleRunCustomBatch()} style={{ width: '100%' }}>
                {evaluating ? 'Evaluating...' : 'Submit Custom Evaluation Batch'}
              </button>
            </div>
          )}

          {evalResult?.evaluation && (
            <div style={{ marginTop: '1.25rem', borderTop: '1px solid var(--border)', paddingTop: '1.15rem', display: 'grid', gap: '1rem' }}>
              {evalResult.evaluation.snapshot && (
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, minmax(0, 1fr))', gap: '0.65rem' }}>
                  <div className="kpi-card" style={{ background: '#f8fafc', padding: '0.75rem', boxShadow: 'none' }}>
                    <span className="kpi-label">Demographic Parity</span>
                    <div style={{ fontSize: '1.25rem', fontWeight: 800, color: evalResult.evaluation.snapshot.demographic_parity_diff > 0.1 ? '#dc2626' : '#059669' }}>
                      {evalResult.evaluation.snapshot.demographic_parity_diff.toFixed(4)}
                    </div>
                    <span className="kpi-hint">Limit: &le; 0.10</span>
                  </div>
                  <div className="kpi-card" style={{ background: '#f8fafc', padding: '0.75rem', boxShadow: 'none' }}>
                    <span className="kpi-label">Equalized Odds</span>
                    <div style={{ fontSize: '1.25rem', fontWeight: 800, color: evalResult.evaluation.snapshot.equalized_odds_diff > 0.1 ? '#dc2626' : '#059669' }}>
                      {evalResult.evaluation.snapshot.equalized_odds_diff.toFixed(4)}
                    </div>
                    <span className="kpi-hint">Limit: &le; 0.10</span>
                  </div>
                  <div className="kpi-card" style={{ background: '#f8fafc', padding: '0.75rem', boxShadow: 'none' }}>
                    <span className="kpi-label">Overall PSI Drift</span>
                    <div style={{ fontSize: '1.25rem', fontWeight: 800, color: evalResult.evaluation.snapshot.psi_score > 0.2 ? '#dc2626' : evalResult.evaluation.snapshot.psi_score > 0.1 ? '#d97706' : '#059669' }}>
                      {evalResult.evaluation.snapshot.psi_score.toFixed(4)}
                    </div>
                    <span className="kpi-hint">Limit: &lt; 0.20</span>
                  </div>
                </div>
              )}

              {/* Per-Group Fairness Breakdown Chart */}
              {evalResult.evaluation.group_metrics && evalResult.evaluation.group_metrics.length > 0 && (
                <div>
                  <h3 style={{ fontSize: '0.88rem', fontWeight: 700, margin: '0 0 0.45rem' }}>
                    Per-Group Fairness Breakdown (Explainable Disparity)
                  </h3>
                  <div style={{ width: '100%', height: 210 }}>
                    <ResponsiveContainer>
                      <BarChart
                        data={evalResult.evaluation.group_metrics.map((g) => ({
                          group: g.group,
                          'Predicted Rate %': Number((g.positive_prediction_rate * 100).toFixed(1)),
                          'True Positive %': Number((g.true_positive_rate * 100).toFixed(1)),
                          'False Positive %': Number((g.false_positive_rate * 100).toFixed(1)),
                        }))}
                      >
                        <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                        <XAxis dataKey="group" tick={{ fontSize: 11 }} />
                        <YAxis tick={{ fontSize: 11 }} />
                        <Tooltip />
                        <Legend wrapperStyle={{ fontSize: '11px' }} />
                        <Bar dataKey="Predicted Rate %" fill="#2563eb" radius={[4, 4, 0, 0]} />
                        <Bar dataKey="True Positive %" fill="#059669" radius={[4, 4, 0, 0]} />
                        <Bar dataKey="False Positive %" fill="#f59e0b" radius={[4, 4, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>
              )}

              {/* Feature PSI + Drift Distribution Chart */}
              {Object.keys(psiPerFeature).length > 0 && (
                <div>
                  <div style={{ fontSize: '0.84rem', fontWeight: 700, marginBottom: '0.4rem' }}>Feature PSI Scores</div>
                  <div style={{ display: 'flex', gap: '0.45rem', flexWrap: 'wrap', marginBottom: '0.75rem' }}>
                    {Object.entries(psiPerFeature).map(([feat, psiVal], idx) => (
                      <button
                        key={feat}
                        type="button"
                        onClick={() => setSelectedDriftFeatureIdx(idx)}
                        className={`status-pill ${Number(psiVal) > 0.25 ? 'CRITICAL' : Number(psiVal) > 0.1 ? 'WARNING' : 'RESOLVED'}`}
                        style={{ cursor: 'pointer' }}
                      >
                        {feat}: {Number(psiVal).toFixed(4)}
                      </button>
                    ))}
                  </div>

                  {activeDriftChart && activeDriftChart.bins?.length > 0 && (
                    <div>
                      <div style={{ fontSize: '0.8rem', color: 'var(--text-muted)', marginBottom: '0.4rem' }}>
                        <strong>{activeDriftChart.feature}</strong> shift: Ref mean {activeDriftChart.ref_mean} &rarr; Current mean{' '}
                        {activeDriftChart.curr_mean}
                      </div>
                      <div style={{ width: '100%', height: 185 }}>
                        <ResponsiveContainer>
                          <BarChart data={activeDriftChart.bins}>
                            <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                            <XAxis dataKey="bucket" tick={{ fontSize: 10 }} />
                            <YAxis tick={{ fontSize: 10 }} unit="%" />
                            <Tooltip />
                            <Legend wrapperStyle={{ fontSize: '11px' }} />
                            <Bar dataKey="reference_pct" name="Reference %" fill="#94a3b8" radius={[3, 3, 0, 0]} />
                            <Bar dataKey="current_pct" name="Current %" fill="#4f46e5" radius={[3, 3, 0, 0]} />
                          </BarChart>
                        </ResponsiveContainer>
                      </div>
                    </div>
                  )}
                </div>
              )}

              {/* Violations */}
              {evalResult.evaluation.violations?.length > 0 ? (
                <div className="error-message">
                  <strong style={{ display: 'block', marginBottom: '0.35rem' }}>
                    {evalResult.evaluation.violations.length} Governance Violation(s) Logged as Alerts:
                  </strong>
                  <ul style={{ margin: 0, paddingLeft: '1.15rem', fontSize: '0.82rem' }}>
                    {evalResult.evaluation.violations.map((v, idx) => (
                      <li key={idx}>
                        <strong>{v.metric}</strong> = {v.value.toFixed(4)} (Limit {v.threshold}) — {v.regulatory_reference}
                      </li>
                    ))}
                  </ul>
                </div>
              ) : (
                <div className="success-message" style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                  <IconCheck size={16} />
                  <span>No fairness or drift policy thresholds exceeded in this cohort.</span>
                </div>
              )}

              <div className="button-group">
                <Link to={`/systems/${selectedSystemId}`} className="btn btn-secondary btn-sm">
                  View System Scorecard &rarr;
                </Link>
                <Link to="/monitoring" className="btn btn-secondary btn-sm">
                  Review Alerts &rarr;
                </Link>
                <Link to="/audit" className="btn btn-secondary btn-sm">
                  Generate Audit PDF &rarr;
                </Link>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
