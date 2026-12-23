import { useEffect, useState } from 'react';
import { NavLink, Route, Routes, useLocation } from 'react-router-dom';
import { fetchPlatformStatus, PlatformStatus } from './api/argusApi';
import { BrandLogo } from './components/BrandLogo';
import {
  IconActivity,
  IconDashboard,
  IconFlask,
  IconLayers,
  IconMenu,
  IconMessageScale,
  IconShieldCheck,
} from './components/Icons';
import AuditPage from './pages/Audit';
import DashboardPage from './pages/Dashboard';
import ModelLabPage from './pages/ModelLab';
import MonitoringPage from './pages/Monitoring';
import NotFoundPage from './pages/NotFound';
import QAPage from './pages/QA';
import RegistryPage from './pages/Registry';
import SystemDetailPage from './pages/SystemDetail';
import './App.css';

const ROUTE_LABELS: Array<{ prefix: string; title: string }> = [
  { prefix: '/model-lab', title: 'Model Lab & Explainability' },
  { prefix: '/registry', title: 'AI System Registry' },
  { prefix: '/monitoring', title: 'Monitoring, Alerts & Remediation' },
  { prefix: '/audit', title: 'Audit Dossiers & Integrity' },
  { prefix: '/qa', title: 'Governance & Legal Q&A' },
  { prefix: '/systems/', title: 'System Governance Dossier' },
  { prefix: '/', title: 'Executive Overview' },
];

function App() {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [status, setStatus] = useState<PlatformStatus | null>(null);
  const location = useLocation();

  useEffect(() => {
    setSidebarOpen(false);
  }, [location.pathname]);

  useEffect(() => {
    fetchPlatformStatus().then(setStatus).catch(() => setStatus(null));
  }, []);

  const currentLabel =
    ROUTE_LABELS.find((r) => (r.prefix === '/' ? location.pathname === '/' : location.pathname.startsWith(r.prefix)))
      ?.title ?? 'Axiom Governance';

  return (
    <div className="app-shell">
      {sidebarOpen && <div className="sidebar-backdrop" onClick={() => setSidebarOpen(false)} />}

      <aside className={`sidebar ${sidebarOpen ? 'open' : ''}`}>
        <BrandLogo />

        <div>
          <div className="nav-section-label">Governance Workspace</div>
          <nav>
            <NavLink to="/" end className={({ isActive }) => (isActive ? 'nav-link active' : 'nav-link')}>
              <IconDashboard />
              <span>Overview</span>
            </NavLink>
            <NavLink to="/model-lab" className={({ isActive }) => (isActive ? 'nav-link active' : 'nav-link')}>
              <IconFlask />
              <span>Model Lab &amp; XAI</span>
            </NavLink>
            <NavLink to="/registry" className={({ isActive }) => (isActive ? 'nav-link active' : 'nav-link')}>
              <IconLayers />
              <span>System Registry</span>
            </NavLink>
            <NavLink to="/monitoring" className={({ isActive }) => (isActive ? 'nav-link active' : 'nav-link')}>
              <IconActivity />
              <span>Monitoring &amp; Tasks</span>
            </NavLink>
            <NavLink to="/audit" className={({ isActive }) => (isActive ? 'nav-link active' : 'nav-link')}>
              <IconShieldCheck />
              <span>Audit Dossiers</span>
            </NavLink>
            <NavLink to="/qa" className={({ isActive }) => (isActive ? 'nav-link active' : 'nav-link')}>
              <IconMessageScale />
              <span>Regulatory Q&amp;A</span>
            </NavLink>
          </nav>
        </div>

        <div className="sidebar-footer">
          <div>
            <span className="engine-status-dot" />
            <strong>ARGUS Core</strong> Active
          </div>
          <div>
            EU AI Act Index:{' '}
            <strong>{status?.rag_corpus?.EU_AI_ACT ? `${status.rag_corpus.EU_AI_ACT} chunks` : 'Checking...'}</strong>
          </div>
          <div>
            Mode:{' '}
            <strong>
              {status?.llm?.mode === 'llm_assisted'
                ? `${status.llm.provider} (${status.llm.model})`
                : 'Local ML + RAG'}
            </strong>
          </div>
        </div>
      </aside>

      <div className="workspace-column">
        <header className="topbar">
          <div className="topbar-left">
            <button
              type="button"
              className="mobile-menu-btn"
              aria-label="Toggle navigation"
              onClick={() => setSidebarOpen((v) => !v)}
            >
              <IconMenu />
            </button>
            <strong style={{ fontSize: '0.95rem', color: '#0f172a' }}>{currentLabel}</strong>
          </div>

          <div className="topbar-pills">
            <span className={`telemetry-pill ${status?.rag_corpus?.indexed ? 'ok' : ''}`}>
              EU AI Act RAG: {status?.rag_corpus?.EU_AI_ACT ?? '...'} provisions
            </span>
            <span className="telemetry-pill info">
              ML Engines: {status?.ml_domains?.length ?? 4} live
            </span>
            <span className="telemetry-pill">
              {status?.database?.includes('postgres') ? 'PostgreSQL + pgvector' : status?.database ?? 'Connecting...'}
            </span>
          </div>
        </header>

        <main className="content">
          <Routes>
            <Route path="/" element={<DashboardPage />} />
            <Route path="/model-lab" element={<ModelLabPage />} />
            <Route path="/registry" element={<RegistryPage />} />
            <Route path="/monitoring" element={<MonitoringPage />} />
            <Route path="/audit" element={<AuditPage />} />
            <Route path="/qa" element={<QAPage />} />
            <Route path="/systems/:systemId" element={<SystemDetailPage />} />
            <Route path="*" element={<NotFoundPage />} />
          </Routes>
        </main>
      </div>
    </div>
  );
}

export default App;
