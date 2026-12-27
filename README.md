# GPU cost calculator

Is a GPU workload cheaper on [Modal](https://modal.com) or on an always-on GPU server, and at what traffic does that flip?

It simulates a day of random arrivals, bills every container for its cold start, its work and the time it stays warm, then compares that with a fleet of always-on servers sized for the same acceptable wait.

Live: https://rohangandotra18--gpu-cost-calculator-calculator.us-east.modal.run

## Run it
```bash
uv venv && uv pip install "fastapi[standard]" modal pytest
.venv/bin/uvicorn gpucost.api:web --port 8765
```

## Test it
```bash
.venv/bin/python -m pytest
```

## Deploy it
```bash
.venv/bin/modal setup
.venv/bin/modal deploy app.py
```
This publishes the page and a price check that runs every Monday. The check fails its run when a Modal price no longer matches `gpucost/prices.json`. It never edits prices.

## What to know about the numbers
- Prices were read from each provider's own page on 2026-12-25. Sources are in `gpucost/prices.json`.
- The weekly check covers Modal's prices only. Server prices are reviewed by hand.
- Storage, data transfer, reserved and spot discounts, and tax are left out.
- The estimate has not been checked against a real Modal bill yet. That is first in the backlog in `PLAN.md`.

An independent project, not made by or affiliated with Modal.
