import { describe, expect, it } from 'vitest';
import { analyzeTabStops, buildSarifReport, type TabStopRecord } from '../focusEngine';

function makeStop(overrides: Partial<TabStopRecord>): TabStopRecord {
  return {
    step: 1,
    selector: '#btn',
    tag: 'button',
    label: 'Action',
    rect: { x: 40, y: 100, width: 120, height: 38 },
    tabindex: null,
    cssOrder: '0',
    parentFlexDir: 'row',
    isInline: false,
    occludedRatio: 0,
    occludedBy: '',
    hasVisibleFocus: true,
    ...overrides,
  };
}

describe('tabaudit browser geometry engine', () => {
  it('scores a clean LTR focus layout at 100 PASS', () => {
    const stops = [
      makeStop({ step: 1, selector: '#a', label: 'First', rect: { x: 20, y: 80, width: 100, height: 36 } }),
      makeStop({ step: 2, selector: '#b', label: 'Second', rect: { x: 140, y: 80, width: 100, height: 36 } }),
      makeStop({ step: 3, selector: '#c', label: 'Third', rect: { x: 20, y: 140, width: 100, height: 36 } }),
    ];
    const summary = analyzeTabStops(stops, 'clean');
    expect(summary.verdict).toBe('PASS');
    expect(summary.score).toBe(100);
    expect(summary.findings).toHaveLength(0);
  });

  it('catches WCAG 2.4.3 row-reverse jump, 2.4.11 occlusion, 2.4.7 missing ring, 2.5.8 target size, and 2.1.2 trap', () => {
    const stops = [
      makeStop({
        step: 1,
        selector: '#priority',
        label: 'Hijacked',
        tabindex: 2,
        rect: { x: 320, y: 200, width: 120, height: 36 },
      }),
      makeStop({
        step: 2,
        selector: '#obscured',
        label: 'Hidden Link',
        occludedRatio: 1.0,
        occludedBy: '#sticky-bar',
        rect: { x: 40, y: 12, width: 160, height: 32 },
      }),
      makeStop({
        step: 3,
        selector: '#confirm',
        label: 'Confirm',
        parentFlexDir: 'row-reverse',
        rect: { x: 260, y: 120, width: 110, height: 36 },
      }),
      makeStop({
        step: 4,
        selector: '#back',
        label: 'Back',
        parentFlexDir: 'row-reverse',
        hasVisibleFocus: false,
        rect: { x: 40, y: 120, width: 110, height: 36 },
      }),
      makeStop({
        step: 5,
        selector: '#close',
        label: 'Close',
        rect: { x: 40, y: 190, width: 16, height: 16 },
      }),
    ];

    const summary = analyzeTabStops(stops, 'broken', { selector: '#modal-loop', step: 5 });
    const ruleIds = new Set(summary.findings.map((f) => f.ruleId));

    expect(summary.verdict).toBe('FAIL');
    expect(summary.trapDetected).toBe(true);
    expect(ruleIds.has('WCAG_212_KEYBOARD_TRAP')).toBe(true);
    expect(ruleIds.has('WCAG_243_POSITIVE_TABINDEX')).toBe(true);
    expect(ruleIds.has('WCAG_2411_FOCUS_OBSCURED')).toBe(true);
    expect(ruleIds.has('WCAG_243_FOCUS_ORDER')).toBe(true);
    expect(ruleIds.has('WCAG_247_FOCUS_INVISIBLE')).toBe(true);
    expect(ruleIds.has('WCAG_258_TARGET_SIZE')).toBe(true);

    const sarif = buildSarifReport(summary) as { version: string; runs: Array<{ results: unknown[] }> };
    expect(sarif.version).toBe('2.1.0');
    expect(sarif.runs[0].results.length).toBe(summary.findings.length);
  });
});
