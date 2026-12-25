import { useCallback, useEffect, useRef, useState } from 'react';
import {
  CheckCircle2,
  Download,
  Eye,
  EyeOff,
  Moon,
  RefreshCw,
  ShieldAlert,
  Sun,
  Terminal,
  Workflow,
} from 'lucide-react';
import { CliGuide } from './components/CliGuide';
import { SandboxCanvas, type ScenarioId } from './components/SandboxCanvas';
import { auditSandboxContainer, buildSarifReport, type AuditSummary } from './lib/focusEngine';

type ActiveTab = 'playground' | 'cli';

const SCENARIOS: Array<{ id: ScenarioId; label: string }> = [
  { id: 'broken-checkout', label: 'Broken Flex + Sticky Header' },
  { id: 'broken-order-trap', label: 'CSS Order + Focus Trap' },
  { id: 'wcag-compliant', label: 'WCAG 2.2 AA Compliant' },
  { id: 'custom-html', label: 'Custom HTML Paste' },
];

const DEFAULT_CUSTOM_HTML = `<!doctype html>
<html>
<head>
<style>
  body { margin: 0; font-family: system-ui, sans-serif; padding: 16px; background: #fafafa; }
  .bar { display: flex; flex-direction: row-reverse; justify-content: flex-end; gap: 10px; margin-top: 12px; }
  button { padding: 8px 14px; min-height: 36px; border: 1px solid #18181b; border-radius: 6px; background: #fff; }
  .tiny { width: 16px; height: 16px; min-height: 16px; padding: 0; font-size: 10px; }
</style>
</head>
<body>
  <h3 style="margin:0 0 6px;font-size:15px;">Paste Any Component HTML/CSS</h3>
  <p style="margin:0 0 10px;font-size:12px;color:#52525b;">Runs inside a script-free sandboxed iframe.</p>
  <div class="bar">
    <button id="c-submit">Submit</button>
    <button id="c-cancel">Cancel</button>
  </div>
  <div style="margin-top:14px;display:flex;gap:10px;align-items:center;">
    <button id="c-icon" class="tiny" aria-label="Close">x</button>
    <button id="c-next" tabindex="1">Positive Tabindex</button>
  </div>
</body>
</html>`;

function downloadBlob(filename: string, data: unknown) {
  const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

export function App() {
  const [activeTab, setActiveTab] = useState<ActiveTab>('playground');
  const [scenario, setScenario] = useState<ScenarioId>('broken-checkout');
  const [showOverlay, setShowOverlay] = useState(true);
  const [selectedStep, setSelectedStep] = useState<number | null>(null);
  const [summary, setSummary] = useState<AuditSummary | null>(null);
  const [theme, setTheme] = useState<'light' | 'dark'>('light');
  const [customHtml, setCustomHtml] = useState<string>(DEFAULT_CUSTOM_HTML);
  const stageRef = useRef<HTMLDivElement | null>(null);
  const iframeRef = useRef<HTMLIFrameElement | null>(null);

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
  }, [theme]);

  const runAudit = useCallback(() => {
    if (scenario === 'custom-html') {
      const doc = iframeRef.current?.contentDocument;
      if (!doc || !doc.body) return;
      const result = auditSandboxContainer(doc.body, scenario);
      setSummary(result);
      return;
    }
    if (!stageRef.current) return;
    const result = auditSandboxContainer(stageRef.current, scenario);
    setSummary(result);
  }, [scenario]);

  useEffect(() => {
    if (activeTab !== 'playground') return;
    const raf = window.requestAnimationFrame(() => {
      runAudit();
    });
    const onResize = () => runAudit();
    window.addEventListener('resize', onResize);
    return () => {
      window.cancelAnimationFrame(raf);
      window.removeEventListener('resize', onResize);
    };
  }, [activeTab, scenario, runAudit]);

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="topbar-inner">
          <div className="brand">
            <div className="brand-mark" aria-hidden="true">
              TA
            </div>
            <div>
              <div className="brand-title">tabaudit</div>
              <div className="brand-sub">WCAG 2.2 Keyboard Focus Geometry &amp; Tab-Order Auditor</div>
            </div>
          </div>

          <div className="nav-controls">
            <div className="tab-group" role="tablist" aria-label="Workspace views">
              <button
                type="button"
                role="tab"
                className="tab-btn"
                aria-selected={activeTab === 'playground'}
                onClick={() => setActiveTab('playground')}
              >
                <Workflow size={14} />
                Playground
              </button>
              <button
                type="button"
                role="tab"
                className="tab-btn"
                aria-selected={activeTab === 'cli'}
                onClick={() => setActiveTab('cli')}
              >
                <Terminal size={14} />
                CLI &amp; Action
              </button>
            </div>

            <button
              type="button"
              className="icon-btn"
              aria-label={theme === 'light' ? 'Switch to dark mode' : 'Switch to light mode'}
              onClick={() => setTheme((prev) => (prev === 'light' ? 'dark' : 'light'))}
            >
              {theme === 'light' ? <Moon size={15} /> : <Sun size={15} />}
            </button>
          </div>
        </div>
      </header>

      <main className="main-wrap">
        {activeTab === 'playground' ? (
          <div className="workspace-grid">
            <section className="panel">
              <div className="panel-head">
                <h1 className="panel-title">Interactive DOM Focus Sandbox</h1>
                <div className="btn-group">
                  <button type="button" className="btn-secondary" onClick={() => setShowOverlay((v) => !v)}>
                    {showOverlay ? <EyeOff size={14} /> : <Eye size={14} />}
                    {showOverlay ? 'Hide Overlay' : 'Show Overlay'}
                  </button>
                  <button type="button" className="btn-primary" onClick={runAudit}>
                    <RefreshCw size={14} />
                    Re-run Audit
                  </button>
                </div>
              </div>

              <div className="panel-body">
                <div className="scenario-bar" role="group" aria-label="Test scenarios">
                  {SCENARIOS.map((item) => (
                    <button
                      key={item.id}
                      type="button"
                      className="scenario-pill"
                      aria-pressed={scenario === item.id}
                      onClick={() => {
                        setSelectedStep(null);
                        setScenario(item.id);
                      }}
                    >
                      {item.label}
                    </button>
                  ))}
                </div>

                {scenario === 'custom-html' && (
                  <div className="custom-editor-wrap">
                    <label htmlFor="custom-html-input" className="custom-editor-label">
                      Custom HTML / CSS Snippet (script execution disabled)
                    </label>
                    <textarea
                      id="custom-html-input"
                      className="custom-editor-box"
                      value={customHtml}
                      onChange={(e) => setCustomHtml(e.target.value)}
                    />
                  </div>
                )}

                <SandboxCanvas
                  scenario={scenario}
                  stageRef={stageRef}
                  iframeRef={iframeRef}
                  customHtml={customHtml}
                  onIframeLoad={() => window.requestAnimationFrame(() => runAudit())}
                  summary={summary}
                  showOverlay={showOverlay}
                  selectedStep={selectedStep}
                />

                <div className="legend-bar">
                  <span className="legend-item">
                    <span className="swatch" style={{ background: '#18181b' }} />
                    Numbered Tab stop
                  </span>
                  <span className="legend-item">
                    <span className="swatch" style={{ background: '#dc2626' }} />
                    WCAG 2.4.3 backward jump / missing ring
                  </span>
                  <span className="legend-item">
                    <span className="swatch" style={{ background: '#d97706' }} />
                    WCAG 2.4.11 sticky-header occlusion
                  </span>
                </div>
              </div>
            </section>

            <aside className="panel">
              <div className="panel-head">
                <h2 className="panel-title">WCAG 2.2 Geometry Scorecard</h2>
                <div className="btn-group">
                  <button
                    type="button"
                    className="btn-secondary"
                    disabled={!summary}
                    onClick={() => summary && downloadBlob(`tabaudit-${scenario}.json`, summary)}
                  >
                    <Download size={13} />
                    JSON
                  </button>
                  <button
                    type="button"
                    className="btn-secondary"
                    disabled={!summary}
                    onClick={() =>
                      summary && downloadBlob(`tabaudit-${scenario}.sarif`, buildSarifReport(summary))
                    }
                  >
                    <Download size={13} />
                    SARIF
                  </button>
                </div>
              </div>

              <div className="panel-body">
                {summary && (
                  <>
                    <div className="verdict-row">
                      <span
                        className={`verdict-badge ${summary.verdict === 'PASS' ? 'verdict-pass' : 'verdict-fail'}`}
                        data-testid="audit-verdict"
                      >
                        {summary.verdict === 'PASS' ? <CheckCircle2 size={14} /> : <ShieldAlert size={14} />}
                        {summary.verdict}
                      </span>
                      <span className="score-big" data-testid="audit-score">
                        {summary.score}/100
                      </span>
                    </div>

                    <div className="counts-strip">
                      <div className="count-box">
                        <div className="count-val">{summary.stops.length}</div>
                        <div className="count-lbl">Tab Stops</div>
                      </div>
                      <div className="count-box">
                        <div className="count-val">{summary.counts.critical}</div>
                        <div className="count-lbl">Critical</div>
                      </div>
                      <div className="count-box">
                        <div className="count-val">{summary.counts.high}</div>
                        <div className="count-lbl">High</div>
                      </div>
                      <div className="count-box">
                        <div className="count-val">{summary.counts.medium}</div>
                        <div className="count-lbl">Medium</div>
                      </div>
                    </div>

                    {summary.findings.length === 0 ? (
                      <div className="clean-empty">
                        All {summary.stops.length} focusable controls follow clean LTR visual order, remain
                        100% uncovered, show visible focus indicators, and satisfy the 24x24 CSS px target
                        size floor.
                      </div>
                    ) : (
                      <div className="findings-list">
                        {summary.findings.map((f, idx) => (
                          <button
                            key={`${f.ruleId}-${f.step}-${idx}`}
                            type="button"
                            className="finding-card"
                            data-selected={selectedStep === f.step}
                            onClick={() => setSelectedStep((curr) => (curr === f.step ? null : f.step))}
                          >
                            <div className="finding-top">
                              <span className={`sev-tag sev-${f.severity}`}>{f.severity}</span>
                              <span className="finding-meta">
                                Step #{f.step} &middot; WCAG {f.wcag}
                              </span>
                            </div>
                            <p className="finding-msg">{f.message}</p>
                            <p className="finding-meta">
                              <code>{f.selector}</code> &mdash; {f.evidence}
                            </p>
                            <p className="finding-fix">{f.remediation}</p>
                          </button>
                        ))}
                      </div>
                    )}

                    <div className="sequence-strip" aria-label="Visited Tab sequence">
                      {summary.stops.map((stop) => (
                        <span key={`seq-${stop.step}`} className="seq-chip">
                          #{stop.step} {stop.label || stop.selector}
                        </span>
                      ))}
                    </div>
                  </>
                )}
              </div>
            </aside>
          </div>
        ) : (
          <CliGuide />
        )}
      </main>

      <footer className="footer">
        100% client-side DOM &amp; geometry analysis &middot; Playwright CLI + SARIF 2.1.0 + GitHub Action
        available at{' '}
        <a href="https://github.com/ZeroneBlaize/tabaudit" target="_blank" rel="noreferrer">
          ZeroneBlaize/tabaudit
        </a>
      </footer>
    </div>
  );
}
