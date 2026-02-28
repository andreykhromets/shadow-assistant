# Shadow Assistant

AI-powered computer activity monitor with two-layer architecture.

## Overview

Shadow Assistant is an intelligent activity monitoring system that:

- **Layer 1**: Always-on focus tracking (window/app switches) for digital wellbeing + stuck detection
- **Layer 2**: On-demand screen recording for workflow learning and use case discovery

## Architecture

```
Layer 1: Focus Event Stream (always-on, lightweight)
  - Captures: window focus, app switches, tab changes
  - Cost: Zero AI tokens
  - Storage: ~1-5 MB/day

Layer 2: Recording Mode (on-demand, high-fidelity)
  - Full screen + audio + input events
  - Triggered: manually ("watch this") or via anomaly detection
```

## Use Cases

1. **Digital Wellbeing** — Time stats & analysis
2. **Stuck Detection** — Nudges when same screen for too long
3. **Workflow Learning** — "Teach mode" with full recording
4. **Use Case Discovery** — Anomaly-triggered recording

## Status

Phase 0 (Focus Tracker MVP) — Not started.

Full design: [UC6-shadow-assistant-v2.md](./UC6-shadow-assistant-v2.md)

## Tech Stack

- Python (focus tracker, analysis)
- Chrome Extension (tab tracking)
- OBS/FFmpeg (recording)
- OpenClaw (intelligence layer)

## License

MIT
