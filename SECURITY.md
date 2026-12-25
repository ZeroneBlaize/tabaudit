# Security Policy

## Supported Versions

`tabaudit` is actively maintained on the `main` branch.

## Reporting a Vulnerability

If you discover a security vulnerability in the CLI, Playwright runner, GitHub Action, or web playground, please report it privately rather than opening a public issue:

- **Contact:** `zeroneblaize+github@gmail.com`

Please include reproduction steps, affected command/input or browser environment, and expected vs. observed impact. We aim to acknowledge reports within 72 hours.

## Security Model

- The **Interactive Playground PWA** executes 100% client-side in the browser with zero backend servers, zero telemetry, and zero outbound data transmission.
- The **Playwright CLI** launches an isolated headless Chromium context to audit the explicit URL or local HTML file supplied by the caller.
- The **GitHub Action** binds all inputs through `env:` variables rather than direct shell interpolation to prevent command injection.
