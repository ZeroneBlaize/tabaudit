import { useState } from 'react';
import { Check, Copy } from 'lucide-react';

const CLI_SNIPPET = `pip install "git+https://github.com/ZeroneBlaize/tabaudit.git"
playwright install chromium

tabaudit check https://staging.example.com \\
  --viewport 1440x900 \\
  --overlay-out tab-path.png \\
  --format sarif \\
  --out tabaudit.sarif \\
  --fail-on high`;

const ACTION_SNIPPET = `name: WCAG 2.2 Keyboard Focus Audit
on: [pull_request]

jobs:
  tabaudit:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: ZeroneBlaize/tabaudit@main
        with:
          target: https://preview.example.com
          viewport: 1440x900
          format: sarif
          output: tabaudit.sarif
          overlay-out: tab-path.png
          fail-on: high`;

const RULES = [
  {
    rule: 'WCAG_243_FOCUS_ORDER',
    wcag: '2.4.3 (A)',
    why: 'Catches flex-direction: row-reverse, CSS order, and Grid visual-vs-Tab jumps.',
  },
  {
    rule: 'WCAG_243_POSITIVE_TABINDEX',
    wcag: '2.4.3 (A)',
    why: 'Flags positive tabindex values that hijack natural DOM navigation flow.',
  },
  {
    rule: 'WCAG_2411_FOCUS_OBSCURED',
    wcag: '2.4.11 (AA) / 2.4.12 (AAA)',
    why: 'Samples a 3x3 interior grid via elementsFromPoint() to quantify sticky-header occlusion.',
  },
  {
    rule: 'WCAG_247_FOCUS_INVISIBLE',
    wcag: '2.4.7 (AA)',
    why: 'Compares focused vs. blurred pixel crops and computed style deltas to detect outline: none.',
  },
  {
    rule: 'WCAG_212_KEYBOARD_TRAP',
    wcag: '2.1.2 (A)',
    why: 'Detects closed Tab cycles where sequential keystrokes cannot escape a widget.',
  },
  {
    rule: 'WCAG_258_TARGET_SIZE',
    wcag: '2.5.8 (AA)',
    why: 'Measures rendered bounding boxes against the 24x24 CSS px minimum hit target.',
  },
];

export function CliGuide() {
  const [copiedId, setCopiedId] = useState<string | null>(null);

  const copyText = async (id: string, text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedId(id);
      window.setTimeout(() => setCopiedId((curr) => (curr === id ? null : curr)), 1600);
    } catch {
      setCopiedId(null);
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>
      <div className="guide-grid">
        <section className="panel">
          <div className="panel-head">
            <h2 className="panel-title">Playwright CLI Usage</h2>
            <button
              type="button"
              className="btn-secondary"
              onClick={() => void copyText('cli', CLI_SNIPPET)}
            >
              {copiedId === 'cli' ? <Check size={14} /> : <Copy size={14} />}
              {copiedId === 'cli' ? 'Copied' : 'Copy CLI'}
            </button>
          </div>
          <div className="panel-body">
            <p className="finding-meta">
              Runs real Chromium sequential Tab keystrokes against any local HTML file or staging URL, emitting
              SARIF 2.1.0, Markdown, JSON, and an annotated <code>tab-path.png</code> overlay.
            </p>
            <pre className="code-block">
              <code>{CLI_SNIPPET}</code>
            </pre>
          </div>
        </section>

        <section className="panel">
          <div className="panel-head">
            <h2 className="panel-title">GitHub Action (SARIF + Visual Artifact)</h2>
            <button
              type="button"
              className="btn-secondary"
              onClick={() => void copyText('action', ACTION_SNIPPET)}
            >
              {copiedId === 'action' ? <Check size={14} /> : <Copy size={14} />}
              {copiedId === 'action' ? 'Copied' : 'Copy YAML'}
            </button>
          </div>
          <div className="panel-body">
            <p className="finding-meta">
              Drop into pull-request CI to block regressions when sticky banners obscure focused controls or CSS
              layout refactors invert Tab order.
            </p>
            <pre className="code-block">
              <code>{ACTION_SNIPPET}</code>
            </pre>
          </div>
        </section>
      </div>

      <section className="panel">
        <div className="panel-head">
          <h2 className="panel-title">6 Rendered-Geometry Checks Static Linters Miss</h2>
        </div>
        <div className="panel-body" style={{ overflowX: 'auto' }}>
          <table className="rules-table">
            <thead>
              <tr>
                <th>Rule ID</th>
                <th>WCAG 2.2</th>
                <th>What tabaudit Measures in a Real Browser</th>
              </tr>
            </thead>
            <tbody>
              {RULES.map((row) => (
                <tr key={row.rule}>
                  <td>
                    <code>{row.rule}</code>
                  </td>
                  <td>{row.wcag}</td>
                  <td>{row.why}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
