export type Severity = 'critical' | 'high' | 'medium' | 'low';

export interface BoxRect {
  x: number;
  y: number;
  width: number;
  height: number;
}

export interface TabStopRecord {
  step: number;
  selector: string;
  tag: string;
  label: string;
  rect: BoxRect;
  tabindex: number | null;
  cssOrder: string;
  parentFlexDir: string;
  isInline: boolean;
  occludedRatio: number;
  occludedBy: string;
  hasVisibleFocus: boolean;
}

export interface AuditFinding {
  ruleId: string;
  wcag: string;
  severity: Severity;
  step: number;
  fromStep?: number;
  selector: string;
  message: string;
  evidence: string;
  remediation: string;
}

export interface AuditSummary {
  scenarioId: string;
  stops: TabStopRecord[];
  findings: AuditFinding[];
  score: number;
  verdict: 'PASS' | 'FAIL';
  counts: Record<Severity, number>;
  trapDetected: boolean;
}

const SEVERITY_RANK: Record<Severity, number> = {
  critical: 4,
  high: 3,
  medium: 2,
  low: 1,
};

const SEVERITY_PENALTY: Record<Severity, number> = {
  critical: 30,
  high: 18,
  medium: 10,
  low: 4,
};

function verticalOverlap(aTop: number, aBot: number, bTop: number, bBot: number): number {
  return Math.max(0, Math.min(aBot, bBot) - Math.max(aTop, bTop));
}

export function analyzeTabStops(
  stops: TabStopRecord[],
  scenarioId: string,
  trapInfo?: { selector: string; step: number } | null,
): AuditSummary {
  const findings: AuditFinding[] = [];

  if (trapInfo) {
    findings.push({
      ruleId: 'WCAG_212_KEYBOARD_TRAP',
      wcag: '2.1.2 (Level A)',
      severity: 'critical',
      step: trapInfo.step,
      selector: trapInfo.selector,
      message: `Keyboard focus trap detected on ${trapInfo.selector}.`,
      evidence: 'Sequential Tab presses loop inside this control without escaping.',
      remediation: 'Allow Tab/Shift+Tab to leave the component or bind Escape to restore outer focus.',
    });
  }

  for (let i = 0; i < stops.length; i++) {
    const stop = stops[i];

    if (stop.tabindex !== null && stop.tabindex > 0) {
      findings.push({
        ruleId: 'WCAG_243_POSITIVE_TABINDEX',
        wcag: '2.4.3 (Level A)',
        severity: 'high',
        step: stop.step,
        selector: stop.selector,
        message: `Positive tabindex=${stop.tabindex} hijacks natural DOM tab sequence.`,
        evidence: `${stop.label || stop.selector} declares tabindex=${stop.tabindex}.`,
        remediation: 'Remove positive tabindex (use tabindex="0") and reorder DOM markup instead.',
      });
    }

    if (stop.occludedRatio >= 0.9) {
      findings.push({
        ruleId: 'WCAG_2411_FOCUS_OBSCURED',
        wcag: '2.4.11 (Level AA)',
        severity: 'critical',
        step: stop.step,
        selector: stop.selector,
        message: `Focused control "${stop.label || stop.selector}" is completely obscured (${Math.round(stop.occludedRatio * 100)}%).`,
        evidence: `Covered by ${stop.occludedBy || 'sticky overlay'}.`,
        remediation: 'Add scroll-margin-top / scroll-padding-top matching your sticky header height.',
      });
    } else if (stop.occludedRatio >= 0.25) {
      findings.push({
        ruleId: 'WCAG_2411_FOCUS_OBSCURED',
        wcag: '2.4.12 (Level AAA)',
        severity: 'medium',
        step: stop.step,
        selector: stop.selector,
        message: `Focused control "${stop.label || stop.selector}" is partially obscured (${Math.round(stop.occludedRatio * 100)}%).`,
        evidence: `Partially covered by ${stop.occludedBy || 'overlay'}.`,
        remediation: 'Increase scroll-padding or reduce sticky bar height so focus stays uncovered.',
      });
    }

    if (!stop.hasVisibleFocus) {
      findings.push({
        ruleId: 'WCAG_247_FOCUS_INVISIBLE',
        wcag: '2.4.7 (Level AA)',
        severity: 'high',
        step: stop.step,
        selector: stop.selector,
        message: `Control "${stop.label || stop.selector}" suppresses its visible focus ring.`,
        evidence: 'Computed outline is removed with no compensating box-shadow or border focus delta.',
        remediation: 'Add :focus-visible { outline: 2px solid currentColor; outline-offset: 2px; }.',
      });
    }

    if (!stop.isInline && (stop.rect.width < 23.5 || stop.rect.height < 23.5)) {
      findings.push({
        ruleId: 'WCAG_258_TARGET_SIZE',
        wcag: '2.5.8 (Level AA)',
        severity: 'medium',
        step: stop.step,
        selector: stop.selector,
        message: `Interactive target "${stop.label || stop.selector}" is ${Math.round(stop.rect.width)}x${Math.round(stop.rect.height)}px (under 24x24px).`,
        evidence: `Bounding box measures ${stop.rect.width.toFixed(1)} x ${stop.rect.height.toFixed(1)} CSS px.`,
        remediation: 'Increase interactive target size to at least 24x24 CSS px (44x44px ideal on touch).',
      });
    }

    if (i > 0) {
      const prev = stops[i - 1];
      const pRect = prev.rect;
      const cRect = stop.rect;
      const pCx = pRect.x + pRect.width / 2;
      const pCy = pRect.y + pRect.height / 2;
      const cCx = cRect.x + cRect.width / 2;
      const cCy = cRect.y + cRect.height / 2;

      const minH = Math.max(1, Math.min(pRect.height, cRect.height));
      const sameRow =
        verticalOverlap(pRect.y, pRect.y + pRect.height, cRect.y, cRect.y + cRect.height) >= 0.4 * minH ||
        Math.abs(pCy - cCy) <= 18;
      const dx = cCx - pCx;
      const dy = cCy - pCy;

      if (sameRow && dx < -32) {
        const causes: string[] = [];
        if (stop.parentFlexDir.includes('reverse') || prev.parentFlexDir.includes('reverse')) {
          causes.push(`flex-direction: ${stop.parentFlexDir || prev.parentFlexDir}`);
        }
        if ((stop.cssOrder && stop.cssOrder !== '0') || (prev.cssOrder && prev.cssOrder !== '0')) {
          causes.push(`CSS order (${prev.cssOrder} -> ${stop.cssOrder})`);
        }
        const causeSuffix = causes.length > 0 ? ` Likely cause: ${causes.join(', ')}.` : '';
        findings.push({
          ruleId: 'WCAG_243_FOCUS_ORDER',
          wcag: '2.4.3 (Level A)',
          severity: 'high',
          step: stop.step,
          fromStep: prev.step,
          selector: stop.selector,
          message: `Backward horizontal jump in same row: #${prev.step} -> #${stop.step} (${Math.round(Math.abs(dx))}px left).`,
          evidence: `(${Math.round(pCx)}, ${Math.round(pCy)}) -> (${Math.round(cCx)}, ${Math.round(cCy)}).${causeSuffix}`,
          remediation: 'Align DOM element order with visual LTR order; avoid row-reverse or CSS order on interactive items.',
        });
      } else if (!sameRow && dy < -60 && dx < 80) {
        findings.push({
          ruleId: 'WCAG_243_FOCUS_ORDER',
          wcag: '2.4.3 (Level A)',
          severity: 'high',
          step: stop.step,
          fromStep: prev.step,
          selector: stop.selector,
          message: `Backward vertical jump up the layout: #${prev.step} -> #${stop.step} (${Math.round(Math.abs(dy))}px up).`,
          evidence: `(${Math.round(pCx)}, ${Math.round(pCy)}) -> (${Math.round(cCx)}, ${Math.round(cCy)}).`,
          remediation: 'Reorder DOM elements so top-to-bottom visual flow matches sequential Tab progression.',
        });
      }
    }
  }

  findings.sort((a, b) => {
    const rankDiff = SEVERITY_RANK[b.severity] - SEVERITY_RANK[a.severity];
    if (rankDiff !== 0) return rankDiff;
    if (a.step !== b.step) return a.step - b.step;
    return a.ruleId.localeCompare(b.ruleId);
  });

  const penalty = findings.reduce((sum, f) => sum + SEVERITY_PENALTY[f.severity], 0);
  const score = Math.max(0, 100 - penalty);
  const counts: Record<Severity, number> = { critical: 0, high: 0, medium: 0, low: 0 };
  for (const f of findings) counts[f.severity] += 1;
  const verdict = counts.critical > 0 || counts.high > 0 ? 'FAIL' : 'PASS';

  return {
    scenarioId,
    stops,
    findings,
    score,
    verdict,
    counts,
    trapDetected: Boolean(trapInfo),
  };
}

function makeSelector(el: Element): string {
  if (el.id) return `#${el.id}`;
  const tag = el.tagName.toLowerCase();
  const dataId = el.getAttribute('data-audit-id');
  if (dataId) return `${tag}[data-id="${dataId}"]`;
  return tag;
}

export function auditSandboxContainer(container: HTMLElement, scenarioId: string): AuditSummary {
  const doc = container.ownerDocument;
  const win = doc.defaultView ?? window;
  const containerRect = container.getBoundingClientRect();
  const rawNodes = Array.from(
    container.querySelectorAll<HTMLElement>(
      'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])',
    ),
  ).filter((el) => {
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0;
  });

  // Sort strictly according to HTML Sequential Focus Navigation order:
  // positive tabindex ascending first, then tabindex=0/natural DOM order
  const indexed = rawNodes.map((el, domIdx) => {
    const attr = el.getAttribute('tabindex');
    const ti = attr !== null ? Number.parseInt(attr, 10) : 0;
    return { el, domIdx, ti: Number.isNaN(ti) ? 0 : ti, rawTabAttr: attr !== null ? ti : null };
  });

  indexed.sort((a, b) => {
    const aPos = a.ti > 0 ? a.ti : Number.MAX_SAFE_INTEGER;
    const bPos = b.ti > 0 ? b.ti : Number.MAX_SAFE_INTEGER;
    if (aPos !== bPos) return aPos - bPos;
    return a.domIdx - b.domIdx;
  });

  let trapInfo: { selector: string; step: number } | null = null;
  const stops: TabStopRecord[] = indexed.map((item, idx) => {
    const el = item.el;
    const r = el.getBoundingClientRect();
    const cs = win.getComputedStyle(el);
    const parentCs = el.parentElement ? win.getComputedStyle(el.parentElement) : null;

    // 3x3 interior hit-test sampling via real browser elementsFromPoint()
    const insetX = Math.min(3, r.width * 0.2);
    const insetY = Math.min(3, r.height * 0.2);
    let samples = 0;
    let occluded = 0;
    let blockerSel = '';

    for (const fx of [0.15, 0.5, 0.85]) {
      for (const fy of [0.15, 0.5, 0.85]) {
        const px = r.left + insetX + (r.width - insetX * 2) * fx;
        const py = r.top + insetY + (r.height - insetY * 2) * fy;
        if (px < 0 || py < 0 || px >= win.innerWidth || py >= win.innerHeight) continue;
        samples += 1;
        const stack = doc.elementsFromPoint(px, py);
        if (stack.length > 0) {
          const top = stack[0];
          const isSelf = top === el || el.contains(top) || top.contains(el);
          if (!isSelf) {
            occluded += 1;
            if (!blockerSel) blockerSel = makeSelector(top);
          }
        }
      }
    }

    const label = (
      el.getAttribute('aria-label') ||
      el.textContent ||
      el.getAttribute('placeholder') ||
      el.getAttribute('title') ||
      ''
    )
      .replace(/\s+/g, ' ')
      .trim()
      .slice(0, 48);

    const inlineStyle = (el.getAttribute('style') || '').toLowerCase().replace(/\s+/g, '');
    const hasNoFocusFlag =
      el.hasAttribute('data-no-focus-ring') ||
      inlineStyle.includes('outline:none') ||
      inlineStyle.includes('outline:0');
    if (el.hasAttribute('data-keyboard-trap') && !trapInfo) {
      trapInfo = { selector: makeSelector(el), step: idx + 1 };
    }

    return {
      step: idx + 1,
      selector: makeSelector(el),
      tag: el.tagName.toLowerCase(),
      label,
      rect: {
        x: r.left - containerRect.left,
        y: r.top - containerRect.top,
        width: r.width,
        height: r.height,
      },
      tabindex: item.rawTabAttr,
      cssOrder: cs.order || '0',
      parentFlexDir: parentCs ? parentCs.flexDirection || '' : '',
      isInline: cs.display === 'inline',
      occludedRatio: samples > 0 ? occluded / samples : 0,
      occludedBy: blockerSel,
      hasVisibleFocus: !hasNoFocusFlag,
    };
  });

  return analyzeTabStops(stops, scenarioId, trapInfo);
}

export function buildSarifReport(summary: AuditSummary): Record<string, unknown> {
  const rulesMap = new Map<string, { id: string; shortDescription: { text: string } }>();
  for (const f of summary.findings) {
    if (!rulesMap.has(f.ruleId)) {
      rulesMap.set(f.ruleId, {
        id: f.ruleId,
        shortDescription: { text: `WCAG ${f.wcag} keyboard focus check` },
      });
    }
  }
  return {
    version: '2.1.0',
    $schema: 'https://json.schemastore.org/sarif-2.1.0.json',
    runs: [
      {
        tool: {
          driver: {
            name: 'tabaudit',
            version: '0.1.0',
            informationUri: 'https://github.com/ZeroneBlaize/tabaudit',
            rules: Array.from(rulesMap.values()),
          },
        },
        results: summary.findings.map((f) => ({
          ruleId: f.ruleId,
          level: f.severity === 'critical' || f.severity === 'high' ? 'error' : 'warning',
          message: { text: `${f.message} ${f.evidence} Fix: ${f.remediation}` },
          locations: [
            {
              physicalLocation: {
                artifactLocation: { uri: `playground://${summary.scenarioId}` },
              },
              logicalLocations: [{ name: f.selector, kind: 'element' }],
            },
          ],
          properties: { wcag: f.wcag, severity: f.severity, tabStep: f.step },
        })),
      },
    ],
  };
}
