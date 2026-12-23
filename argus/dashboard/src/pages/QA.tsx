import { FormEvent, useState } from 'react';
import { apiErrorMessage, askGovernanceQuestion } from '../api/argusApi';
import { MarkdownView } from '../components/MarkdownView';

interface RowSource {
  table?: string;
  id?: string;
  system_id?: string;
  name?: string;
  risk_tier?: string;
  owner_team?: string;
  severity?: string;
  title?: string;
  resolved?: boolean;
}

interface Citation {
  article?: string;
  canonical_citation?: string;
  title?: string;
  excerpt?: string;
  page_number?: number;
}

interface QAResponseData {
  answer: string;
  sources: string[];
  row_sources?: RowSource[];
  citations?: Citation[];
  query_type: string;
  status?: string;
  needs_review: boolean;
  needs_review_reasons?: string[];
  llm_provider?: string;
  llm_model?: string | null;
}

const SAMPLE_QUESTIONS = [
  'Which systems are high risk?',
  'Which systems have unresolved critical alerts?',
  'Why is Apex Virtual Financial Advisor limited risk?',
  'What does Article 5 prohibit?',
  'What does Article 50 require?',
  'What does Article 14 require for high-risk AI systems?',
  'What are the obligations under Annex III point 5(b)?',
];

function QAPage() {
  const [question, setQuestion] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [result, setResult] = useState<QAResponseData | null>(null);

  async function handleAsk(qToAsk?: string) {
    const q = (qToAsk || question).trim();
    if (!q || q.length < 5) {
      setError('Please enter a question with at least 5 characters.');
      return;
    }

    setLoading(true);
    setError('');
    setResult(null);

    try {
      const data = await askGovernanceQuestion(q);
      setResult(data);
    } catch (err) {
      setError(apiErrorMessage(err, 'Failed to query Governance Q&A service.'));
    } finally {
      setLoading(false);
    }
  }

  function handlePresetClick(preset: string) {
    setQuestion(preset);
    void handleAsk(preset);
  }

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    void handleAsk();
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Governance &amp; Regulatory Q&amp;A</h1>
          <p className="page-subtitle">
            Deterministic SQL routing for inventory and alert queries, plus grounded Vector RAG over the 574 indexed EU AI Act (Regulation 2024/1689) provisions.
          </p>
        </div>
      </div>

      <div className="card" style={{ marginBottom: '1.5rem' }}>
        <h2 className="section-heading">Sample Queries</h2>
        <div className="button-group" style={{ marginBottom: '1.2rem' }}>
          {SAMPLE_QUESTIONS.map((q) => (
            <button
              key={q}
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => handlePresetClick(q)}
            >
              {q}
            </button>
          ))}
        </div>

        <form onSubmit={onSubmit}>
          <div className="form-field" style={{ marginBottom: 0 }}>
            <label htmlFor="qa-input">Ask About Registered AI Systems, Alerts, or EU AI Act Articles &amp; Annexes</label>
            <div style={{ display: 'flex', gap: '0.75rem', flexWrap: 'wrap' }}>
              <input
                id="qa-input"
                type="text"
                style={{ flex: 1, minWidth: '240px' }}
                placeholder="e.g., What are the obligations under Annex III point 5(b)?"
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                disabled={loading}
                required
              />
              <button type="submit" className="btn" disabled={loading || !question.trim()}>
                {loading ? 'Retrieving...' : 'Ask Axiom'}
              </button>
            </div>
          </div>
        </form>

        {error && <div className="error-message" style={{ marginTop: '1rem' }}>{error}</div>}
      </div>

      {result && (
        <div className="card" style={{ borderTop: '4px solid #2563eb' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem', flexWrap: 'wrap', gap: '0.5rem' }}>
            <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center', flexWrap: 'wrap' }}>
              <span className="status-pill INFO">{result.query_type.replace(/_/g, ' ').toUpperCase()}</span>
              <span className={`status-pill ${result.needs_review ? 'WARNING' : 'RESOLVED'}`}>
                {result.needs_review ? 'Advisory — Verify Citation' : 'Deterministic SQL Grounded'}
              </span>
            </div>
            <span style={{ fontSize: '0.82rem', color: 'var(--text-muted)' }}>
              Engine:{' '}
              <strong>
                {result.llm_provider === 'none' || !result.llm_provider
                  ? 'Grounded Extractive Retrieval / SQL'
                  : `${result.llm_provider} (${result.llm_model})`}
              </strong>
            </span>
          </div>

          <h2 className="section-heading">Answer</h2>
          <div className="explain-box" style={{ marginBottom: '1.25rem' }}>
            <MarkdownView content={result.answer} />
          </div>

          {result.citations && result.citations.length > 0 && (
            <div style={{ marginBottom: '1.25rem' }}>
              <h3 style={{ fontSize: '0.95rem', fontWeight: 700, margin: '0 0 0.6rem' }}>
                Grounded Legal Citations ({result.citations.length})
              </h3>
              <ul className="citation-list">
                {result.citations.map((c, idx) => (
                  <li className="citation-item" key={idx}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
                      <strong style={{ color: '#1d4ed8' }}>{c.canonical_citation || c.article || 'Provision'}</strong>
                      {c.page_number && (
                        <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                          EU AI Act p. {c.page_number}
                        </span>
                      )}
                    </div>
                    {c.title && <div style={{ fontWeight: 600, fontSize: '0.86rem', marginTop: '0.2rem' }}>{c.title}</div>}
                    {c.excerpt && <p style={{ margin: '0.3rem 0 0', fontSize: '0.83rem', color: 'var(--text-secondary)' }}>{c.excerpt}</p>}
                  </li>
                ))}
              </ul>
            </div>
          )}

          {result.row_sources && result.row_sources.length > 0 && (
            <div style={{ marginBottom: '1.25rem' }}>
              <h3 style={{ fontSize: '0.95rem', fontWeight: 700, margin: '0 0 0.6rem' }}>
                Referenced PostgreSQL Records ({result.row_sources.length})
              </h3>
              <div className="table-wrap">
                <table className="table">
                  <thead>
                    <tr>
                      <th>Table</th>
                      <th>Name / Title</th>
                      <th>Identifier</th>
                      <th>Status / Tier</th>
                    </tr>
                  </thead>
                  <tbody>
                    {result.row_sources.map((row, idx) => (
                      <tr key={idx}>
                        <td><code>{row.table || 'ai_systems'}</code></td>
                        <td><strong>{row.name || row.title || 'Record'}</strong></td>
                        <td><code>{row.system_id || row.id}</code></td>
                        <td>
                          {row.risk_tier ? (
                            <span className={`status-pill ${row.risk_tier}`}>{row.risk_tier}</span>
                          ) : row.severity ? (
                            <span className={`status-pill ${row.severity}`}>{row.severity} ({row.resolved ? 'Resolved' : 'Open'})</span>
                          ) : (
                            'Active'
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {result.sources && result.sources.length > 0 && (
            <div>
              <h3 style={{ fontSize: '0.92rem', fontWeight: 700, margin: '0 0 0.4rem' }}>
                Retrieved Source Passages ({result.sources.length})
              </h3>
              <ul style={{ margin: 0, paddingLeft: '1.2rem', fontSize: '0.84rem', color: '#1e40af', display: 'grid', gap: '0.25rem' }}>
                {result.sources.map((src, idx) => (
                  <li key={idx}>{src}</li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

export default QAPage;
