# Workflow Automation Pricing 2027 — Open Dataset, Cost CLI & n8n Docker Compose Generator

[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](./LICENSE)
[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-blue.svg)](#quick-start)
[![Zero Dependencies](https://img.shields.io/badge/Dependencies-0-brightgreen.svg)](#quick-start)
[![Live Calculator](https://img.shields.io/badge/Live%20Calculator-CalcFlows-c2410c.svg)](https://calcflows.com/)

Open, version-controlled **late-2026 / 2027 workflow automation pricing JSON** and a zero-dependency Python CLI comparing **12 stacks** across execution-based, task-based, credit-based, and self-hosted VPS billing models — plus a local **production n8n `docker-compose.yml` + cryptographic `.env` + `Caddyfile` generator**.

- **Interactive Web Calculator (44 pages)**: https://calcflows.com/ *(staging mirror: https://calcflows.pages.dev/)*
- **Browser-Local n8n Docker Compose Generator**: https://calcflows.com/docker-compose-generator/
- **Public Machine-Readable JSON Feed**: https://calcflows.com/workflow-pricing-2026-12.json

---

## Why Workflow Automation Bills Explode in 2027

Running **10,000 workflow runs/month** with **5 non-AI action steps**, **1 AI/LLM step**, and **2 five-minute polling triggers** (annual billing) bills radically differently across platforms:

| Stack | Billing Model | Billed Units / mo | Monthly Cost | Annual Cost | vs Zapier Pro |
| :--- | :--- | :---: | :---: | :---: | :---: |
| **n8n Self-Hosted (Hetzner VPS)** | Self-Hosted (Unlimited steps) | 10,000 execs | **$5/mo** | $60/yr | **-$5,808/yr** |
| **n8n Self-Hosted (Vultr NVMe)** | Self-Hosted (Unlimited steps) | 10,000 execs | **$12/mo** | $144/yr | **-$5,724/yr** |
| **Activepieces Self-Hosted (MIT)** | Self-Hosted (Unlimited steps) | 10,000 execs | **$12/mo** | $144/yr | **-$5,724/yr** |
| **Microsoft Power Automate** | Seat / Daily Action Cap | 70,000 actions | **$15/mo** | $180/yr | **-$5,688/yr** |
| **n8n Cloud (Pro)** | Per-Execution (Step-unlimited) | 10,000 execs | **$50/mo** | $600/yr | **-$5,268/yr** |
| **Make.com Core (Webhooks)** | Per-Credit (0 poll tax) | 70,000 credits | **$68/mo** | $816/yr | **-$5,052/yr** |
| **Make.com Core (2x 5-min Poll)** | Per-Credit (+17,280 poll tax) | 87,280 credits | **$107/mo** | $1,284/yr | **-$4,584/yr** |
| **Make.com Pro (2x 5-min Poll)** | Per-Credit (+17,280 poll tax) | 87,280 credits | **$166/mo** | $1,992/yr | **-$3,876/yr** |
| **Activepieces Cloud** | Flow Credits + $0.007 overage | 20,000 credits | **$90/mo** | $1,080/yr | **-$4,788/yr** |
| **Pipedream Connect** | Compute Credits *(Workflows sunsetting)* | 20,000 credits | **$219/mo** | $2,628/yr | **-$3,240/yr** |
| **Gumloop Pro** | AI Credits (4x AI multiplier) | 90,000 credits | **$387/mo** | $4,644/yr | **-$1,224/yr** |
| **Zapier Professional** | Per-Task (3x AI step tax) | 80,000 tasks | **$489/mo** | $5,868/yr | Baseline |
| **Zapier Team (25 seats)** | Per-Task (3x AI step tax) | 80,000 tasks | **$599/mo** | $7,188/yr | +$1,320/yr |

### Key 2026–2027 Hidden Taxes Captured by This Engine
1. **Zapier AI Step 3x Tax**: Native AI steps multiply task consumption by 3x on top of per-action counting.
2. **Make.com 5-Minute Polling Drain**: Every 5-minute polling trigger burns **8,640 credits/month** even with zero events (switching 2 pollers to webhooks drops Make Core from **$107/mo → $68/mo**).
3. **Make Core 300K Hard Cap**: Workloads exceeding 300,000 credits/month automatically escalate to Make Pro tiers.
4. **Pipedream Standalone Workflows Sunset**: Pricing tracks the transition to Pipedream Connect (`$99/mo` annual / `$150/mo` monthly for 10K credits, `$0.012` overage).

---

## Quick Start

Requires only Python 3.9+ (zero third-party packages).

```bash
# 1. Run default 10K runs/mo benchmark across all 12 platforms
python3 flow_cost_cli.py

# 2. Switch Make.com from polling triggers to webhooks and compare 3 stacks
python3 flow_cost_cli.py --runs 10000 --steps 5 --ai-steps 1 --webhooks \
  --compare make-core zapier-professional n8n-self-hosted-vultr

# 3. Model 50K tasks/mo with DevOps maintenance allowance ($37.50/mo)
python3 flow_cost_cli.py --runs 50000 --steps 5 --ai-steps 0 --include-ops

# 4. FinOps CI Budget Gate (exits code 2 if monthly cost exceeds threshold)
python3 flow_cost_cli.py --runs 25000 --steps 6 --ai-steps 2 \
  --compare zapier-professional --budget-monthly-usd 250 --json

# 5. Generate hardened Postgres 16 + Redis 7 Queue Mode n8n Docker stack locally
python3 flow_cost_cli.py --gen-docker --out-dir ./n8n-stack \
  --domain n8n.yourdomain.com --email ops@yourdomain.com --mode queue --workers 2
```

## Run Tests

```bash
python3 -m unittest discover -s tests -v
```

---

## Sister Open-Source FinOps Repositories

- **LLM API & GPU Pricing (2027)**: [ADDICTOR/llm-api-pricing-2027](https://github.com/ADDICTOR/llm-api-pricing-2027) → https://calctokens.com/
- **SaaS Merchant of Record Fees (2027)**: [ADDICTOR/saas-mor-pricing-2027](https://github.com/ADDICTOR/saas-mor-pricing-2027) → https://calcmor.com/

## License

MIT — fork, embed in FinOps pipelines, or open a PR whenever a vendor updates pricing.
