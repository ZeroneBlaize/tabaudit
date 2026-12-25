import type { RefObject } from 'react';
import type { AuditSummary } from '../lib/focusEngine';

export type ScenarioId = 'broken-checkout' | 'broken-order-trap' | 'wcag-compliant' | 'custom-html';

interface SandboxCanvasProps {
  scenario: ScenarioId;
  stageRef: RefObject<HTMLDivElement | null>;
  iframeRef: RefObject<HTMLIFrameElement | null>;
  customHtml: string;
  onIframeLoad: () => void;
  summary: AuditSummary | null;
  showOverlay: boolean;
  selectedStep: number | null;
}

export function SandboxCanvas({
  scenario,
  stageRef,
  iframeRef,
  customHtml,
  onIframeLoad,
  summary,
  showOverlay,
  selectedStep,
}: SandboxCanvasProps) {
  const badSteps = new Set(
    (summary?.findings ?? [])
      .filter((f) =>
        ['WCAG_2411_FOCUS_OBSCURED', 'WCAG_247_FOCUS_INVISIBLE', 'WCAG_212_KEYBOARD_TRAP'].includes(
          f.ruleId,
        ),
      )
      .map((f) => f.step),
  );

  const badJumpPairs = new Set(
    (summary?.findings ?? [])
      .filter((f) => f.ruleId === 'WCAG_243_FOCUS_ORDER' && f.fromStep !== undefined)
      .map((f) => `${f.fromStep}->${f.step}`),
  );

  return (
    <div ref={stageRef} className="sandbox-stage" data-testid="sandbox-stage">
      {scenario === 'broken-checkout' && (
        <>
          <header id="sticky-header" className="sb-header">
            <span className="sb-header-title">Demo App (Sticky Header)</span>
            <nav className="sb-nav" aria-label="Demo Navigation">
              <a href="#overview" id="nav-overview" onClick={(e) => e.preventDefault()}>
                Overview
              </a>
              <a href="#billing" id="nav-billing" onClick={(e) => e.preventDefault()}>
                Billing
              </a>
            </nav>
          </header>

          <a
            href="#obscured"
            id="obscured-cta"
            className="sb-obscured-anchor"
            onClick={(e) => e.preventDefault()}
          >
            Hidden Behind Sticky Bar
          </a>

          <div className="sb-body">
            <div className="sb-card">
              <h3>Checkout Actions (flex-direction: row-reverse)</h3>
              <p>Visually ordered Back -&gt; Save Draft -&gt; Confirm, but Tab walks right-to-left.</p>
              <div className="sb-row sb-row-reverse">
                <button type="button" id="btn-confirm" className="sb-btn sb-btn-solid">
                  Confirm Order
                </button>
                <button type="button" id="btn-draft" className="sb-btn">
                  Save Draft
                </button>
                <button
                  type="button"
                  id="btn-back"
                  className="sb-btn sb-btn-nofocus"
                  data-no-focus-ring="true"
                >
                  Back (No Ring)
                </button>
              </div>
            </div>

            <div className="sb-card">
              <h3>Undersized Target &amp; Positive Tabindex</h3>
              <p>Positive tabindex=2 hijacks step #1; Close button is only 16x16 CSS px.</p>
              <div className="sb-row">
                <button type="button" id="btn-tiny" className="sb-btn-tiny" aria-label="Close">
                  x
                </button>
                <button type="button" id="btn-priority" className="sb-btn" tabIndex={2}>
                  Hijacked Tabindex=2
                </button>
              </div>
            </div>
          </div>
        </>
      )}

      {scenario === 'broken-order-trap' && (
        <>
          <header id="trap-header" className="sb-header">
            <span className="sb-header-title">Settings Modal Sandbox</span>
            <nav className="sb-nav" aria-label="Settings Navigation">
              <a href="#profile" id="nav-profile" onClick={(e) => e.preventDefault()}>
                Profile
              </a>
            </nav>
          </header>

          <div className="sb-body">
            <div className="sb-card">
              <h3>Scrambled CSS Order Toolbar</h3>
              <p>CSS order shifts visual position left without updating DOM source order.</p>
              <div className="sb-row">
                <button type="button" id="btn-export" className="sb-btn" style={{ order: 3 }}>
                  Export CSV
                </button>
                <button
                  type="button"
                  id="btn-reset"
                  className="sb-btn sb-btn-nofocus"
                  data-no-focus-ring="true"
                  style={{ order: 1 }}
                >
                  Reset Filters
                </button>
                <button type="button" id="btn-apply" className="sb-btn sb-btn-solid" style={{ order: 2 }}>
                  Apply View
                </button>
              </div>
            </div>

            <div className="sb-card">
              <h3>Unescaped Focus Trap &amp; Micro Icon</h3>
              <p>Custom keydown handler traps Tab inside the dialog control.</p>
              <div className="sb-row">
                <button
                  type="button"
                  id="btn-trapped"
                  className="sb-btn"
                  data-keyboard-trap="true"
                >
                  Trapped Dialog Control
                </button>
                <button type="button" id="btn-help-tiny" className="sb-btn-tiny" aria-label="Help">
                  ?
                </button>
              </div>
            </div>
          </div>
        </>
      )}

      {scenario === 'wcag-compliant' && (
        <>
          <header id="clean-header" className="sb-header">
            <span className="sb-header-title">WCAG 2.2 AA Compliant Layout</span>
            <nav className="sb-nav" aria-label="Clean Navigation">
              <a href="#docs" id="clean-nav-docs" onClick={(e) => e.preventDefault()}>
                Docs
              </a>
              <a href="#settings" id="clean-nav-settings" onClick={(e) => e.preventDefault()}>
                Settings
              </a>
            </nav>
          </header>

          <div className="sb-body">
            <div className="sb-card">
              <h3>Aligned LTR Checkout Flow</h3>
              <p>DOM source order matches left-to-right visual placement with crisp :focus-visible rings.</p>
              <div className="sb-row">
                <button type="button" id="clean-back" className="sb-btn">
                  Back
                </button>
                <button type="button" id="clean-draft" className="sb-btn">
                  Save Draft
                </button>
                <button type="button" id="clean-confirm" className="sb-btn sb-btn-solid">
                  Confirm Order
                </button>
              </div>
            </div>

            <div className="sb-card">
              <h3>Accessible Hit Targets (&gt;= 36px) &amp; Zero Positive Tabindex</h3>
              <p>Natural tabindex=0 flow with clear scroll-margin-top clearance below sticky bars.</p>
              <div className="sb-row">
                <button type="button" id="clean-close" className="sb-btn">
                  Close Panel
                </button>
                <button type="button" id="clean-help" className="sb-btn">
                  Keyboard Shortcuts
                </button>
              </div>
            </div>
          </div>
        </>
      )}

      {scenario === 'custom-html' && (
        <iframe
          ref={iframeRef}
          title="Custom HTML WCAG 2.2 Sandbox"
          sandbox="allow-same-origin"
          srcDoc={customHtml}
          onLoad={onIframeLoad}
          className="custom-sandbox-frame"
        />
      )}

      {showOverlay && summary && summary.stops.length > 0 && (
        <svg className="sandbox-overlay" aria-hidden="true">
          <defs>
            <marker id="arrow-bad" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto">
              <path d="M0,0 L8,4 L0,8 Z" fill="#dc2626" />
            </marker>
            <marker id="arrow-ok" markerWidth="6" markerHeight="6" refX="5" refY="3" orient="auto">
              <path d="M0,0 L6,3 L0,6 Z" fill="#3f3f46" />
            </marker>
          </defs>

          {summary.stops.map((stop) => {
            const isSelected = selectedStep === stop.step;
            const isOccluded = stop.occludedRatio >= 0.25;
            const isBad = badSteps.has(stop.step);
            const stroke = isOccluded
              ? '#d97706'
              : isBad
                ? '#dc2626'
                : isSelected
                  ? '#18181b'
                  : 'rgba(24,24,27,0.45)';
            const fill = isOccluded
              ? 'rgba(217,119,6,0.22)'
              : isBad
                ? 'rgba(220,38,38,0.14)'
                : isSelected
                  ? 'rgba(24,24,27,0.08)'
                  : 'transparent';
            return (
              <rect
                key={`box-${stop.step}`}
                x={stop.rect.x}
                y={stop.rect.y}
                width={stop.rect.width}
                height={stop.rect.height}
                rx={4}
                fill={fill}
                stroke={stroke}
                strokeWidth={isSelected ? 3 : isOccluded || isBad ? 2 : 1}
              />
            );
          })}

          {summary.stops.slice(1).map((stop, idx) => {
            const prev = summary.stops[idx];
            const x1 = prev.rect.x + prev.rect.width / 2;
            const y1 = prev.rect.y + prev.rect.height / 2;
            const x2 = stop.rect.x + stop.rect.width / 2;
            const y2 = stop.rect.y + stop.rect.height / 2;
            const isBadJump = badJumpPairs.has(`${prev.step}->${stop.step}`);
            return (
              <line
                key={`line-${prev.step}-${stop.step}`}
                x1={x1}
                y1={y1}
                x2={x2}
                y2={y2}
                stroke={isBadJump ? '#dc2626' : 'rgba(24,24,27,0.42)'}
                strokeWidth={isBadJump ? 2.5 : 1.5}
                strokeDasharray={isBadJump ? '6 4' : undefined}
                markerEnd={isBadJump ? 'url(#arrow-bad)' : 'url(#arrow-ok)'}
              />
            );
          })}

          {summary.stops.map((stop) => {
            const cx = Math.max(12, stop.rect.x);
            const cy = Math.max(12, stop.rect.y);
            const isBad = badSteps.has(stop.step);
            const isSelected = selectedStep === stop.step;
            return (
              <g key={`badge-${stop.step}`}>
                <circle
                  cx={cx}
                  cy={cy}
                  r={isSelected ? 12 : 10}
                  fill={isBad ? '#dc2626' : '#18181b'}
                  stroke="#ffffff"
                  strokeWidth={2}
                />
                <text
                  x={cx}
                  y={cy + 3.5}
                  textAnchor="middle"
                  fill="#ffffff"
                  fontSize="10"
                  fontWeight="700"
                  fontFamily="ui-monospace, monospace"
                >
                  {stop.step}
                </text>
              </g>
            );
          })}
        </svg>
      )}
    </div>
  );
}
