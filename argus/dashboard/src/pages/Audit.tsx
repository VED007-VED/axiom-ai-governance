import { ChangeEvent, FormEvent, useEffect, useState } from 'react';
import {
  apiErrorMessage,
  downloadAuditPdf,
  fetchAuditRecords,
  fetchSystems,
  formatTime,
  generateAudit,
  verifyAuditPdfServer,
} from '../api/argusApi';
import { IconCheck, IconShieldCheck, IconX } from '../components/Icons';

interface AuditRecord {
  id: string;
  system_id: string;
  system_slug?: string;
  system_name?: string;
  generated_at: string;
  content_hash: string | null;
  generated_by?: string;
}

function AuditPage() {
  const [systems, setSystems] = useState<{ system_id: string; name: string }[]>([]);
  const [auditRecords, setAuditRecords] = useState<AuditRecord[]>([]);
  const [systemId, setSystemId] = useState('');
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [downloadingId, setDownloadingId] = useState<string | null>(null);
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [status, setStatus] = useState('');
  const [error, setError] = useState('');
  const [latestGenerated, setLatestGenerated] = useState<AuditRecord | null>(null);

  // Integrity verification state
  const [verifyRecordId, setVerifyRecordId] = useState('');
  const [verifyHashInput, setVerifyHashInput] = useState('');
  const [uploadedFileName, setUploadedFileName] = useState('');
  const [serverVerificationNote, setServerVerificationNote] = useState('');
  const [verificationResult, setVerificationResult] = useState<{
    status: 'MATCH' | 'MISMATCH' | 'IDLE';
    message: string;
  }>({ status: 'IDLE', message: '' });

  async function loadData() {
    setLoading(true);
    try {
      const [sysList, records] = await Promise.all([fetchSystems(), fetchAuditRecords()]);
      setSystems(sysList);
      setAuditRecords(records);
      if (records.length && !verifyRecordId) {
        setVerifyRecordId(records[0].id);
      }
    } catch (e) {
      setError(apiErrorMessage(e, 'Could not load audit systems or records.'));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadData();
  }, []);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!systemId || busy) return;
    setBusy(true);
    setError('');
    setStatus('Compiling PDF dossier from database state...');
    try {
      const res = await generateAudit(systemId);
      setLatestGenerated(res);
      setStatus('Audit dossier compiled and SHA-256 recorded in ledger.');
      await loadData();
      setVerifyRecordId(res.id);
    } catch (e) {
      setError(apiErrorMessage(e, 'Failed to generate audit dossier.'));
      setStatus('');
    } finally {
      setBusy(false);
    }
  }

  async function handleDownload(recordId: string) {
    setDownloadingId(recordId);
    setError('');
    try {
      await downloadAuditPdf(recordId);
    } catch (e) {
      setError(apiErrorMessage(e, 'Failed to download the audit PDF.'));
    } finally {
      setDownloadingId(null);
    }
  }

  async function handleCopyHash(rec: AuditRecord) {
    if (!rec.content_hash) return;
    try {
      await navigator.clipboard.writeText(rec.content_hash);
      setCopiedId(rec.id);
      setTimeout(() => setCopiedId(null), 1800);
    } catch {
      setVerifyHashInput(rec.content_hash);
      verifyHashAgainstRecord(rec.content_hash, verifyRecordId || rec.id);
    }
  }

  async function handleFileUpload(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploadedFileName(file.name);
    setServerVerificationNote('');
    try {
      const arrayBuffer = await file.arrayBuffer();
      const hashBuffer = await window.crypto.subtle.digest('SHA-256', arrayBuffer);
      const hashHex = Array.from(new Uint8Array(hashBuffer))
        .map((b) => b.toString(16).padStart(2, '0'))
        .join('');
      setVerifyHashInput(hashHex);
      verifyHashAgainstRecord(hashHex, verifyRecordId);

      if (verifyRecordId) {
        try {
          const srv = await verifyAuditPdfServer(verifyRecordId, file);
          setServerVerificationNote(
            `Server byte-check (${srv.file_size_bytes.toLocaleString()} bytes): ${srv.verified ? 'MATCH' : 'MISMATCH'}`
          );
        } catch {
          // Optional server cross-check
        }
      }
    } catch {
      setVerificationResult({
        status: 'MISMATCH',
        message: 'Could not compute SHA-256 digest from uploaded file.',
      });
    }
  }

  function verifyHashAgainstRecord(hashToCheck: string, recordId: string) {
    const record = auditRecords.find((r) => r.id === recordId);
    if (!record) {
      setVerificationResult({
        status: 'MISMATCH',
        message: 'Selected audit record was not found in the ledger.',
      });
      return;
    }

    const cleanInput = hashToCheck.trim().toLowerCase();
    const cleanRecordHash = (record.content_hash || '').trim().toLowerCase();

    if (!cleanInput) {
      setVerificationResult({ status: 'IDLE', message: '' });
      return;
    }

    const label = record.system_name || record.system_slug || record.system_id;
    if (cleanInput === cleanRecordHash) {
      setVerificationResult({
        status: 'MATCH',
        message: `VERIFIED MATCH: SHA-256 matches ledger record for ${label}. The PDF bytes have not been modified since issuance.`,
      });
    } else {
      setVerificationResult({
        status: 'MISMATCH',
        message: `HASH MISMATCH: Uploaded digest differs from stored ledger hash (${cleanRecordHash.slice(0, 20)}...). File does not match this dossier record.`,
      });
    }
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Regulatory Audit Dossiers &amp; Integrity</h1>
          <p className="page-subtitle">
            Compile EU AI Act compliance PDFs via WeasyPrint and cryptographically detect tampering using SHA-256 verification.
          </p>
        </div>
      </div>

      {error && <div className="error-message" style={{ marginBottom: '1rem' }}>{error}</div>}

      <div className="grid-two" style={{ marginBottom: '1.5rem', alignItems: 'start' }}>
        <div className="card">
          <h2 className="section-heading">1. Compile Audit Dossier (PDF)</h2>
          <p style={{ color: 'var(--text-muted)', fontSize: '0.86rem', marginTop: 0 }}>
            Packages system overview, EU AI Act tier &amp; citations, fairness/drift snapshot history, open alerts, remediation tasks, and audit trail into a downloadable PDF.
          </p>

          <form onSubmit={handleSubmit} style={{ marginTop: '1rem' }}>
            <div className="form-field">
              <label htmlFor="systemId">Target AI System</label>
              <select
                id="systemId"
                required
                value={systemId}
                disabled={loading || busy}
                onChange={(e) => {
                  setSystemId(e.target.value);
                  setLatestGenerated(null);
                  setStatus('');
                }}
              >
                <option value="">{loading ? 'Loading systems...' : 'Select a registered system'}</option>
                {systems.map((s) => (
                  <option key={s.system_id} value={s.system_id}>
                    {s.name} ({s.system_id})
                  </option>
                ))}
              </select>
            </div>

            <button className="btn" type="submit" disabled={!systemId || busy} style={{ width: '100%' }}>
              {busy ? 'Compiling PDF Dossier...' : 'Generate Audit Dossier PDF'}
            </button>
          </form>

          {status && <div className="success-message" style={{ marginTop: '0.85rem' }}>{status}</div>}

          {latestGenerated && (
            <div style={{ marginTop: '0.9rem', padding: '0.9rem', background: '#f8fafc', borderRadius: '0.65rem', border: '1px solid var(--border)', fontSize: '0.84rem' }}>
              <div><strong>Record ID:</strong> <code>{latestGenerated.id}</code></div>
              <div style={{ margin: '0.35rem 0', wordBreak: 'break-all' }}>
                <strong>PDF SHA-256:</strong> <code>{latestGenerated.content_hash}</code>
              </div>
              <button
                className="btn btn-secondary btn-sm"
                type="button"
                disabled={downloadingId === latestGenerated.id}
                onClick={() => void handleDownload(latestGenerated.id)}
              >
                {downloadingId === latestGenerated.id ? 'Downloading...' : 'Download Dossier PDF'}
              </button>
            </div>
          )}
        </div>

        <div className="card" style={{ borderLeft: '5px solid #2563eb' }}>
          <h2 className="section-heading" style={{ display: 'flex', alignItems: 'center', gap: '0.45rem' }}>
            <IconShieldCheck size={18} style={{ color: '#2563eb' }} />
            2. Cryptographic Tamper-Evidence Verifier
          </h2>
          <p style={{ color: 'var(--text-muted)', fontSize: '0.86rem', marginTop: 0 }}>
            Verify a downloaded PDF locally via browser WebCrypto (`SHA-256`) and cross-check against the stored audit record.
          </p>

          <div className="form-field">
            <label htmlFor="verifyRecordId">Ledger Record to Compare Against</label>
            <select
              id="verifyRecordId"
              value={verifyRecordId}
              disabled={!auditRecords.length}
              onChange={(e) => {
                setVerifyRecordId(e.target.value);
                if (verifyHashInput) verifyHashAgainstRecord(verifyHashInput, e.target.value);
              }}
            >
              {auditRecords.map((r) => (
                <option key={r.id} value={r.id}>
                  {(r.system_name || r.system_slug || r.system_id)} — {formatTime(r.generated_at)}
                </option>
              ))}
            </select>
          </div>

          <div className="form-field">
            <label htmlFor="pdfUpload">Option A: Upload PDF File</label>
            <input
              id="pdfUpload"
              type="file"
              accept=".pdf"
              onChange={(e) => void handleFileUpload(e)}
              style={{ background: '#f8fafc', padding: '0.5rem' }}
            />
            {uploadedFileName && (
              <span style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>
                File: {uploadedFileName} {serverVerificationNote ? `· ${serverVerificationNote}` : ''}
              </span>
            )}
          </div>

          <div className="form-field">
            <label htmlFor="verifyHashInput">Option B: Paste SHA-256 Hex Digest</label>
            <input
              id="verifyHashInput"
              type="text"
              placeholder="Paste 64-character SHA-256 hash..."
              value={verifyHashInput}
              onChange={(e) => {
                setVerifyHashInput(e.target.value);
                verifyHashAgainstRecord(e.target.value, verifyRecordId);
              }}
              style={{ fontFamily: 'var(--font-mono)', fontSize: '0.82rem' }}
            />
          </div>

          {verificationResult.status !== 'IDLE' && (
            <div
              className={verificationResult.status === 'MATCH' ? 'success-message' : 'error-message'}
              style={{ display: 'flex', gap: '0.5rem', alignItems: 'flex-start' }}
            >
              {verificationResult.status === 'MATCH' ? <IconCheck size={18} style={{ flexShrink: 0, marginTop: '0.1rem' }} /> : <IconX size={18} style={{ flexShrink: 0, marginTop: '0.1rem' }} />}
              <span>{verificationResult.message}</span>
            </div>
          )}
        </div>
      </div>

      {/* Audit Ledger */}
      <div className="card">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem', flexWrap: 'wrap', gap: '0.5rem' }}>
          <div>
            <h2 className="section-heading" style={{ margin: 0 }}>Audit Dossier Ledger ({auditRecords.length})</h2>
            <p style={{ color: 'var(--text-muted)', fontSize: '0.84rem', margin: '0.2rem 0 0' }}>
              Every generated dossier stores its PDF SHA-256 digest in PostgreSQL so post-issuance modifications are detectable.
            </p>
          </div>
          <button className="btn btn-secondary btn-sm" type="button" onClick={() => void loadData()}>
            Refresh Ledger
          </button>
        </div>

        {auditRecords.length === 0 ? (
          <p style={{ color: 'var(--text-muted)' }}>No audit dossiers compiled yet.</p>
        ) : (
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th>Generated</th>
                  <th>AI System</th>
                  <th>Requested By</th>
                  <th>PDF SHA-256 Digest</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {auditRecords.map((rec) => (
                  <tr key={rec.id}>
                    <td style={{ whiteSpace: 'nowrap' }}>{formatTime(rec.generated_at)}</td>
                    <td>
                      <strong>{rec.system_name || rec.system_slug || rec.system_id}</strong>
                      {rec.system_slug && (
                        <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                          <code>{rec.system_slug}</code>
                        </div>
                      )}
                    </td>
                    <td>{rec.generated_by || 'system'}</td>
                    <td>
                      <code style={{ fontSize: '0.78rem', background: '#f1f5f9', padding: '0.2rem 0.45rem', borderRadius: '4px' }}>
                        {rec.content_hash ? `${rec.content_hash.substring(0, 22)}...` : 'N/A'}
                      </code>
                    </td>
                    <td style={{ whiteSpace: 'nowrap' }}>
                      <div className="button-group">
                        <button
                          className="btn btn-sm"
                          type="button"
                          disabled={downloadingId === rec.id}
                          onClick={() => void handleDownload(rec.id)}
                        >
                          {downloadingId === rec.id ? 'Downloading...' : 'Download PDF'}
                        </button>
                        {rec.content_hash && (
                          <button
                            className="btn btn-secondary btn-sm"
                            type="button"
                            onClick={() => void handleCopyHash(rec)}
                          >
                            {copiedId === rec.id ? 'Copied!' : 'Copy Hash'}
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
    </div>
  );
}

export default AuditPage;
