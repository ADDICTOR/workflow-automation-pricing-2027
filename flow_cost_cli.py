#!/usr/bin/env python3
"""
flow_cost_cli.py — Zero-Dependency 2027 Workflow Automation Cost Calculator
& Production n8n Docker Compose Generator (MIT License · https://calcruns.com)

Compare real monthly & annual bills across 12 late-2026 workflow automation stacks:
  n8n Self-Hosted (Hetzner / Vultr NVMe), Activepieces Self-Hosted (MIT),
  n8n Cloud, Activepieces Cloud, Make.com Core & Pro (incl. 5-min polling credit tax),
  Zapier Professional & Team (incl. 3x AI step multiplier), Pipedream Connect,
  Gumloop Pro, and Microsoft Power Automate.

Examples:
  python3 flow_cost_cli.py --runs 10000 --steps 5 --ai-steps 1 --poll 2
  python3 flow_cost_cli.py --runs 10000 --steps 5 --ai-steps 1 --webhooks --compare make-core zapier-professional n8n-self-hosted-vultr
  python3 flow_cost_cli.py --runs 50000 --steps 5 --ai-steps 0 --budget-monthly-usd 100 --compare zapier-professional
  python3 flow_cost_cli.py --gen-docker --domain n8n.example.com --email ops@example.com --mode queue --workers 2
"""

from __future__ import annotations

import argparse
import json
import math
import re
import secrets
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

DEFAULT_DATA = Path(__file__).resolve().parent / "data" / "workflow-pricing-2026-12.json"


def load_platforms(data_path: Path = DEFAULT_DATA) -> Dict[str, Any]:
    raw = json.loads(data_path.read_text(encoding="utf-8"))
    if isinstance(raw, list):
        return {"updated": None, "platforms": raw}
    return raw


def fmt_usd(v: float) -> str:
    if v >= 1000:
        return f"${v:,.0f}"
    if v == 0:
        return "$0"
    if abs(v - round(v)) < 0.005:
        return f"${int(round(v)):,}"
    return f"${v:,.2f}"


def fmt_int(v: float) -> str:
    return f"{int(round(v)):,}"


def _require_finite(name: str, value: float, min_val: float, max_val: Optional[float] = None) -> float:
    v = float(value)
    if not math.isfinite(v):
        raise ValueError(f"{name} must be a finite number (got {value!r}).")
    if v < min_val:
        raise ValueError(f"{name} must be >= {min_val} (got {v}).")
    if max_val is not None and v > max_val:
        raise ValueError(f"{name} must be <= {max_val} (got {v}).")
    return v


def _sanitize_domain(raw: str) -> str:
    cleaned = re.sub(r"^https?://", "", str(raw or "").strip(), flags=re.I)
    cleaned = re.sub(r"/.*$", "", cleaned)
    cleaned = re.sub(r"[^a-zA-Z0-9.-]", "", cleaned)
    return cleaned if ("." in cleaned and not cleaned.startswith(("-", "."))) else "n8n.yourdomain.com"


def _sanitize_email(raw: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9._%+\-@]", "", str(raw or "").strip())
    if "@" in cleaned:
        _, host = cleaned.split("@", 1)
        if "." in host:
            return cleaned
    return "ops@yourdomain.com"


def calc_platform_cost(
    p: Dict[str, Any],
    runs: float,
    steps: float = 5.0,
    ai_steps: float = 1.0,
    poll_triggers: float = 2.0,
    use_webhooks: bool = False,
    annual: bool = True,
    include_ops: bool = False,
    all_platforms: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Exact monthly USD workflow cost math — mirrors CalcRuns web engine bit-for-bit."""
    runs = _require_finite("runs", runs, 1.0)
    steps = _require_finite("steps", steps, 1.0)
    ai_steps = _require_finite("ai_steps", ai_steps, 0.0)
    poll_triggers = _require_finite("poll_triggers", poll_triggers, 0.0)
    price_key = "annual" if annual else "monthly"
    bu = p["billing_unit"]
    tiers = p["tiers"]
    note = ""
    ops_fee = 0.0

    def pick_tier(qty: float, tier_list: List[Dict[str, Any]], overage: float):
        for t in tier_list:
            if qty <= t["max_runs"]:
                return float(t[price_key]), t["spec"]
        top = tier_list[-1]
        extra = max(0.0, qty - top["max_runs"])
        return float(top[price_key]) + extra * float(overage), f"{top['spec']} + overage"

    if bu == "vps_tier":
        load = runs * (1.0 + ai_steps * 0.15)
        units = runs
        unit_label = "execs (unlimited steps)"
        chosen = tiers[-1]
        for t in tiers:
            if load <= t["max_runs"]:
                chosen = t
                break
        base_cost = float(chosen[price_key])
        if load > tiers[-1]["max_runs"]:
            mult = math.ceil(load / tiers[-1]["max_runs"])
            base_cost = float(tiers[-1][price_key]) * mult
            spec = f"{mult}x {tiers[-1]['spec']}"
        else:
            spec = chosen["spec"]
        if include_ops:
            ops_fee = 37.5 if runs <= 100000 else 75.0
        total = base_cost + ops_fee
        return {
            "slug": p["slug"],
            "name": p["name"],
            "category": p.get("category", ""),
            "units": units,
            "unit_label": unit_label,
            "tier_spec": spec,
            "software_usd": round(base_cost, 2),
            "ops_usd": round(ops_fee, 2),
            "monthly_usd": round(total, 2),
            "annual_usd": round(total * 12.0, 2),
            "cost_per_1k_runs": round((total / runs) * 1000.0, 4),
            "note": "+0.5-1h/mo ops" if include_ops else "Unlimited steps",
        }

    if bu == "executions":
        if p["slug"] == "activepieces-cloud":
            units = runs * (1.0 + ai_steps * p.get("ai_multiplier", 1.0))
            unit_label = "flow credits"
            best_cost: Optional[float] = None
            best_spec = tiers[-1]["spec"]
            for t in tiers:
                if t["max_runs"] == 1000 and units > 1000:
                    continue
                extra = max(0.0, units - t["max_runs"])
                c = float(t[price_key]) + extra * float(p.get("overage_per_unit", 0.007))
                if best_cost is None or c < best_cost:
                    best_cost = c
                    best_spec = t["spec"] + (" + overage" if extra > 0 else "")
            total = best_cost if best_cost is not None else 0.0
            spec = best_spec
        else:
            units = runs
            unit_label = "executions"
            total, spec = pick_tier(units, tiers, p.get("overage_per_unit", 0.004))
        return {
            "slug": p["slug"],
            "name": p["name"],
            "category": p.get("category", ""),
            "units": units,
            "unit_label": unit_label,
            "tier_spec": spec,
            "software_usd": round(total, 2),
            "ops_usd": 0.0,
            "monthly_usd": round(total, 2),
            "annual_usd": round(total * 12.0, 2),
            "cost_per_1k_runs": round((total / runs) * 1000.0, 4),
            "note": "Step-unlimited" if p["slug"] == "n8n-cloud" else "$0.007/extra credit",
        }

    if bu == "make_credits":
        poll_checks = 0.0 if use_webhooks else (poll_triggers * 12.0 * 24.0 * 30.0)
        units = runs * (1.0 + steps + ai_steps * p.get("ai_multiplier", 1.0)) + poll_checks
        unit_label = "Make credits"
        cap = p.get("max_cap")
        if cap and units > cap:
            pro_ref = None
            if all_platforms:
                for x in all_platforms:
                    if x["slug"] == "make-pro":
                        pro_ref = x
                        break
            if pro_ref:
                total, spec = pick_tier(units, pro_ref["tiers"], pro_ref.get("overage_per_unit", 0.0008))
                spec = "Core capped at 300K -> " + spec
            else:
                total, spec = pick_tier(units, tiers, p.get("overage_per_unit", 0.0011))
            note = "Exceeds 300K Core cap"
        else:
            total, spec = pick_tier(units, tiers, p.get("overage_per_unit", 0.0008))
            note = f"{fmt_int(poll_checks)} poll credits" if poll_checks > 0 else "Webhooks (0 poll tax)"
        return {
            "slug": p["slug"],
            "name": p["name"],
            "category": p.get("category", ""),
            "units": units,
            "unit_label": unit_label,
            "tier_spec": spec,
            "software_usd": round(total, 2),
            "ops_usd": 0.0,
            "monthly_usd": round(total, 2),
            "annual_usd": round(total * 12.0, 2),
            "cost_per_1k_runs": round((total / runs) * 1000.0, 4),
            "note": note,
        }

    if bu == "zapier_tasks":
        units = runs * (steps + ai_steps * p.get("ai_multiplier", 3.0))
        unit_label = "Zapier tasks"
        total, spec = pick_tier(units, tiers, p.get("overage_per_unit", 0.0028))
        note = f"AI 3x ({int(ai_steps)} AI steps)" if ai_steps > 0 else "0-task filters"
        return {
            "slug": p["slug"],
            "name": p["name"],
            "category": p.get("category", ""),
            "units": units,
            "unit_label": unit_label,
            "tier_spec": spec,
            "software_usd": round(total, 2),
            "ops_usd": 0.0,
            "monthly_usd": round(total, 2),
            "annual_usd": round(total * 12.0, 2),
            "cost_per_1k_runs": round((total / runs) * 1000.0, 4),
            "note": note,
        }

    if bu == "pipedream_credits":
        units = runs * (1.0 + math.ceil(ai_steps * 0.5))
        unit_label = "compute credits"
        total, spec = pick_tier(units, tiers, p.get("overage_per_unit", 0.012))
        return {
            "slug": p["slug"],
            "name": p["name"],
            "category": p.get("category", ""),
            "units": units,
            "unit_label": unit_label,
            "tier_spec": spec,
            "software_usd": round(total, 2),
            "ops_usd": 0.0,
            "monthly_usd": round(total, 2),
            "annual_usd": round(total * 12.0, 2),
            "cost_per_1k_runs": round((total / runs) * 1000.0, 4),
            "note": "Workflows sunsetting -> Connect",
        }

    if bu == "gumloop_credits":
        units = runs * (steps + ai_steps * p.get("ai_multiplier", 4.0))
        unit_label = "Gumloop credits"
        total, spec = pick_tier(units, tiers, p.get("overage_per_unit", 0.005))
        return {
            "slug": p["slug"],
            "name": p["name"],
            "category": p.get("category", ""),
            "units": units,
            "unit_label": unit_label,
            "tier_spec": spec,
            "software_usd": round(total, 2),
            "ops_usd": 0.0,
            "monthly_usd": round(total, 2),
            "annual_usd": round(total * 12.0, 2),
            "cost_per_1k_runs": round((total / runs) * 1000.0, 4),
            "note": "+8%-16% LLM orch fee",
        }

    if bu == "power_seats":
        daily_actions = (runs / 30.0) * (steps + ai_steps + 1.0)
        units = daily_actions * 30.0
        unit_label = "monthly actions"
        exceeds_daily_cap = daily_actions > float(tiers[-1]["max_runs"])
        if runs <= 15000 and daily_actions <= 40000:
            t = tiers[0]
        elif daily_actions <= 250000:
            t = tiers[1]
        else:
            t = tiers[2]
        total = float(t[price_key])
        return {
            "slug": p["slug"],
            "name": p["name"],
            "category": p.get("category", ""),
            "units": units,
            "unit_label": unit_label,
            "tier_spec": t["spec"] + (" (exceeds 1M/day cap)" if exceeds_daily_cap else ""),
            "software_usd": round(total, 2),
            "ops_usd": 0.0,
            "monthly_usd": round(total, 2),
            "annual_usd": round(total * 12.0, 2),
            "cost_per_1k_runs": round((total / runs) * 1000.0, 4),
            "exceeds_daily_cap": exceeds_daily_cap,
            "note": "Exceeds 1M/day cap — enterprise quote required" if exceeds_daily_cap else ("Attended user" if total == 15.0 else "Unattended bot"),
        }

    total, spec = pick_tier(runs, tiers, p.get("overage_per_unit", 0.0))
    return {
        "slug": p["slug"],
        "name": p["name"],
        "category": p.get("category", ""),
        "units": runs,
        "unit_label": "runs",
        "tier_spec": spec,
        "software_usd": round(total, 2),
        "ops_usd": 0.0,
        "monthly_usd": round(total, 2),
        "annual_usd": round(total * 12.0, 2),
        "cost_per_1k_runs": round((total / runs) * 1000.0, 4),
        "note": note,
    }


def generate_n8n_stack(
    domain: str = "n8n.yourdomain.com",
    email: str = "ops@yourdomain.com",
    tz: str = "UTC",
    mode: str = "queue",
    workers: int = 2,
    proxy: str = "caddy",
    prune_days: int = 7,
) -> Dict[str, str]:
    """Generate hardened production n8n docker-compose.yml, cryptographic .env, and Caddyfile locally."""
    domain = _sanitize_domain(domain)
    email = _sanitize_email(email)
    enc_key = secrets.token_hex(24)
    pg_pass = secrets.token_hex(16)
    redis_pass = secrets.token_hex(16)
    prune_hours = max(24, int(prune_days) * 24)
    workers = max(1, int(workers))

    volumes = ["  n8n_storage:", "  postgres_storage:"]
    if mode == "queue":
        volumes.append("  redis_storage:")
    if proxy == "caddy":
        volumes.extend(["  caddy_data:", "  caddy_config:"])

    env_block = [
        "      - DB_TYPE=postgresdb",
        "      - DB_POSTGRESDB_HOST=postgres",
        "      - DB_POSTGRESDB_PORT=5432",
        "      - DB_POSTGRESDB_DATABASE=n8n",
        "      - DB_POSTGRESDB_USER=n8n",
        "      - DB_POSTGRESDB_PASSWORD=${POSTGRES_PASSWORD}",
        "      - N8N_ENCRYPTION_KEY=${N8N_ENCRYPTION_KEY}",
        "      - N8N_HOST=${N8N_DOMAIN}",
        "      - N8N_PORT=5678",
        "      - N8N_PROTOCOL=https",
        *(["      - N8N_PROXY_HOPS=1"] if proxy != "none" else []),
        "      - WEBHOOK_URL=https://${N8N_DOMAIN}/",
        "      - GENERIC_TIMEZONE=${GENERIC_TIMEZONE}",
        "      - TZ=${TZ}",
        "      - N8N_ENFORCE_SETTINGS_FILE_PERMISSIONS=true",
        "      - N8N_RUNNERS_ENABLED=true",
        "      - EXECUTIONS_DATA_PRUNE=true",
        f"      - EXECUTIONS_DATA_MAX_AGE={prune_hours}",
    ]
    if mode == "queue":
        env_block.extend([
            "      - EXECUTIONS_MODE=queue",
            "      - QUEUE_BULL_REDIS_HOST=redis",
            "      - QUEUE_BULL_REDIS_PORT=6379",
            "      - QUEUE_BULL_REDIS_PASSWORD=${REDIS_PASSWORD}",
            "      - OFFLOAD_MANUAL_EXECUTIONS_TO_WORKERS=true",
        ])

    lines = [
        f"# CalcRuns Production n8n Stack ({mode.upper()} + {proxy.upper()})",
        f"# Generated locally — interactive version: https://calcruns.com/docker-compose-generator/",
        f"# Launch: docker compose up -d" + (f" --scale n8n-worker={workers}" if mode == "queue" else ""),
        "",
        "volumes:",
        *volumes,
        "",
        "networks:",
        "  n8n-net:",
        "    driver: bridge",
        "",
        "services:",
        "  postgres:",
        "    image: postgres:16-alpine",
        "    restart: unless-stopped",
        "    environment:",
        "      - POSTGRES_USER=n8n",
        "      - POSTGRES_PASSWORD=${POSTGRES_PASSWORD}",
        "      - POSTGRES_DB=n8n",
        "    volumes:",
        "      - postgres_storage:/var/lib/postgresql/data",
        "    healthcheck:",
        "      test: ['CMD-SHELL', 'pg_isready -U n8n -d n8n']",
        "      interval: 5s",
        "      timeout: 5s",
        "      retries: 10",
        "    networks: [n8n-net]",
        "",
    ]

    if mode == "queue":
        lines.extend([
            "  redis:",
            "    image: redis:7-alpine",
            "    restart: unless-stopped",
            "    environment:",
            "      - REDISCLI_AUTH=${REDIS_PASSWORD}",
            "    command:",
            "      - sh",
            "      - -c",
            "      - 'umask 077 && printf \"requirepass %s\\n\" \"$$REDISCLI_AUTH\" > /tmp/redis.conf && exec redis-server /tmp/redis.conf --appendonly yes'",
            "    volumes:",
            "      - redis_storage:/data",
            "    healthcheck:",
            "      test: ['CMD-SHELL', 'redis-cli ping | grep -q PONG']",
            "      interval: 5s",
            "      timeout: 5s",
            "      retries: 10",
            "    networks: [n8n-net]",
            "",
        ])

    lines.extend([
        "  n8n:",
        "    image: docker.n8n.io/n8nio/n8n:1.123.0",
        "    restart: unless-stopped",
        "    environment:",
        *env_block,
        "    volumes:",
        "      - n8n_storage:/home/node/.n8n",
        "    depends_on:",
        "      postgres:",
        "        condition: service_healthy",
    ])
    if mode == "queue":
        lines.extend([
            "      redis:",
            "        condition: service_healthy",
        ])
    lines.extend(["    networks: [n8n-net]", ""])

    if mode == "queue":
        lines.extend([
            "  n8n-worker:",
            "    image: docker.n8n.io/n8nio/n8n:1.123.0",
            "    restart: unless-stopped",
            "    command: worker --concurrency=10",
            "    environment:",
            *env_block,
            "    volumes:",
            "      - n8n_storage:/home/node/.n8n",
            "    depends_on:",
            "      postgres:",
            "        condition: service_healthy",
            "      redis:",
            "        condition: service_healthy",
            "    networks: [n8n-net]",
            "",
        ])

    if proxy == "caddy":
        lines.extend([
            "  caddy:",
            "    image: caddy:2.8-alpine",
            "    restart: unless-stopped",
            "    ports:",
            "      - '80:80'",
            "      - '443:443'",
            "    volumes:",
            "      - ./Caddyfile:/etc/caddy/Caddyfile:ro",
            "      - caddy_data:/data",
            "      - caddy_config:/config",
            "    depends_on: [n8n]",
            "    networks: [n8n-net]",
            "",
        ])

    env_lines = [
        "# Generated locally via CalcRuns CLI (never uploaded)",
        f"N8N_DOMAIN={domain}",
        f"N8N_EMAIL={email}",
        f"GENERIC_TIMEZONE={tz}",
        f"TZ={tz}",
        f"N8N_ENCRYPTION_KEY={enc_key}",
        f"POSTGRES_PASSWORD={pg_pass}",
    ]
    if mode == "queue":
        env_lines.append(f"REDIS_PASSWORD={redis_pass}")

    caddy = (
        f"{domain} {{\n"
        f"  tls {email}\n"
        f"  encode gzip\n"
        f"  reverse_proxy n8n:5678 {{\n"
        f"    flush_interval -1\n"
        f"  }}\n"
        f"}}\n"
    )

    return {
        "docker-compose.yml": "\n".join(lines),
        ".env": "\n".join(env_lines) + "\n",
        "Caddyfile": caddy,
    }


def render_table(rows: List[Dict[str, Any]], zapier_baseline: float) -> str:
    header = f"{'Platform':<34} {'Billed Units / mo':<22} {'Monthly':>10} {'Annual':>11} {'vs Zapier Pro':>14}  Notes"
    sep = "-" * len(header)
    lines = [header, sep]
    for r in rows:
        diff_yr = (r["monthly_usd"] - zapier_baseline) * 12.0
        diff_str = f"{'-' if diff_yr < 0 else '+'}{fmt_usd(abs(diff_yr))}/yr" if abs(diff_yr) >= 1 else "Baseline"
        unit_str = f"{fmt_int(r['units'])} {r['unit_label'].split()[0]}"
        lines.append(
            f"{r['name'][:34]:<34} {unit_str:<22} {fmt_usd(r['monthly_usd']):>10} {fmt_usd(r['annual_usd']):>11} {diff_str:>14}  {r['note']}"
        )
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="2027 Workflow Automation Cost Calculator (n8n / Zapier / Make / Activepieces) + n8n Docker Compose Generator"
    )
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA, help="Path to workflow pricing JSON")
    parser.add_argument("--runs", type=float, default=10000, help="Monthly workflow executions (default: 10000)")
    parser.add_argument("--steps", type=float, default=5, help="Non-AI action steps per run (default: 5)")
    parser.add_argument("--ai-steps", type=float, default=1, help="AI / LLM steps per run (default: 1)")
    parser.add_argument("--poll", type=float, default=2, help="Number of 5-min polling triggers (default: 2)")
    parser.add_argument("--webhooks", action="store_true", help="Use instant webhooks instead of polling (removes Make poll tax)")
    parser.add_argument("--monthly", action="store_true", help="Use monthly billing instead of annual billing")
    parser.add_argument("--include-ops", action="store_true", help="Add $37.50-$75/mo DevOps time allowance to self-hosted stacks")
    parser.add_argument("--compare", nargs="*", help="Filter to specific platform slugs (e.g. zapier-professional make-core n8n-self-hosted-vultr)")
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON output")
    parser.add_argument("--budget-monthly-usd", type=float, default=None, help="CI gate: exit 2 if any matched platform exceeds this monthly USD budget")
    parser.add_argument("--gen-docker", action="store_true", help="Generate production n8n docker-compose.yml, .env & Caddyfile")
    parser.add_argument("--out-dir", type=Path, default=None, help="Write --gen-docker files to this directory instead of stdout")
    parser.add_argument("--force", action="store_true", help="Allow --gen-docker --out-dir to overwrite existing files (rotates .env secrets!)")
    parser.add_argument("--domain", default="n8n.yourdomain.com", help="Public domain for --gen-docker")
    parser.add_argument("--email", default="ops@yourdomain.com", help="TLS email for --gen-docker")
    parser.add_argument("--tz", default="UTC", help="Timezone for --gen-docker")
    parser.add_argument("--mode", choices=["single", "queue"], default="queue", help="n8n architecture preset for --gen-docker")
    parser.add_argument("--workers", type=int, default=2, help="Queue worker count for --gen-docker")
    parser.add_argument("--proxy", choices=["caddy", "none"], default="caddy", help="Reverse proxy for --gen-docker")
    args = parser.parse_args(argv)

    if args.gen_docker:
        files = generate_n8n_stack(
            domain=args.domain,
            email=args.email,
            tz=args.tz,
            mode=args.mode,
            workers=args.workers,
            proxy=args.proxy,
        )
        if args.out_dir:
            existing = [fname for fname in files if (args.out_dir / fname).exists()]
            if existing and not args.force:
                print(
                    f"Refusing to overwrite existing file(s) in {args.out_dir}: {', '.join(existing)} "
                    "(overwriting .env rotates N8N_ENCRYPTION_KEY and database passwords). Pass --force to overwrite.",
                    file=sys.stderr,
                )
                return 2
            args.out_dir.mkdir(parents=True, exist_ok=True)
            for fname, content in files.items():
                (args.out_dir / fname).write_text(content, encoding="utf-8")
            print(f"Wrote {', '.join(files.keys())} to {args.out_dir}")
        elif args.json:
            print(json.dumps(files, indent=2, allow_nan=False))
        else:
            for fname, content in files.items():
                print(f"===== {fname} =====\n{content}")
        return 0

    try:
        _require_finite("--runs", args.runs, 1.0)
        _require_finite("--steps", args.steps, 1.0)
        _require_finite("--ai-steps", args.ai_steps, 0.0)
        _require_finite("--poll", args.poll, 0.0)
        if args.budget_monthly_usd is not None:
            _require_finite("--budget-monthly-usd", args.budget_monthly_usd, 0.0)
    except ValueError as exc:
        print(f"INVALID INPUT: {exc}", file=sys.stderr)
        return 2

    dataset = load_platforms(args.data)
    all_platforms = dataset["platforms"]
    annual = not args.monthly

    all_results = [
        calc_platform_cost(
            p,
            runs=args.runs,
            steps=args.steps,
            ai_steps=args.ai_steps,
            poll_triggers=args.poll,
            use_webhooks=args.webhooks,
            annual=annual,
            include_ops=args.include_ops,
            all_platforms=all_platforms,
        )
        for p in all_platforms
    ]
    zap_base = next((r["monthly_usd"] for r in all_results if r["slug"] == "zapier-professional"), all_results[-1]["monthly_usd"])

    if args.compare:
        wanted = set(args.compare)
        unknown = wanted - {r["slug"] for r in all_results}
        if unknown:
            print(f"Unknown platform slug(s): {', '.join(sorted(unknown))}", file=sys.stderr)
            return 1
        rows = [r for r in all_results if r["slug"] in wanted]
    else:
        rows = all_results

    rows.sort(key=lambda r: r["monthly_usd"])

    dataset_updated = (
        dataset.get("updated")
        or dataset.get("dataset_version")
        or dataset.get("snapshot_date")
        or dataset.get("as_of")
        or "unknown"
    )

    if args.json:
        print(
            json.dumps(
                {
                    "updated": dataset_updated,
                    "source": "https://calcruns.com/workflow-pricing-2026-12.json",
                    "inputs": {
                        "runs": args.runs,
                        "steps": args.steps,
                        "ai_steps": args.ai_steps,
                        "poll_triggers": 0 if args.webhooks else args.poll,
                        "use_webhooks": args.webhooks,
                        "billing": "annual" if annual else "monthly",
                        "include_ops": args.include_ops,
                    },
                    "zapier_pro_baseline_monthly_usd": zap_base,
                    "results": rows,
                },
                indent=2,
                allow_nan=False,
            )
        )
    else:
        print(
            f"CalcRuns 2027 Benchmark ({fmt_int(args.runs)} runs/mo · {int(args.steps)} steps · "
            f"{int(args.ai_steps)} AI steps · {'Webhooks' if args.webhooks else f'{int(args.poll)}x 5-min pollers'} · "
            f"{'Annual' if annual else 'Monthly'})\n"
        )
        print(render_table(rows, zap_base))
        print("\nInteractive calculator & visual Docker Compose builder: https://calcruns.com/")

    if args.budget_monthly_usd is not None:
        cap_breaches = [r for r in rows if r.get("exceeds_daily_cap")]
        if cap_breaches:
            names = ", ".join(f"{b['slug']} ({fmt_int(b['units'] / 30.0)} actions/day > 1M modeled cap)" for b in cap_breaches)
            print(f"\nBUDGET GATE FAILED (UNSUPPORTED CAPACITY): {names}", file=sys.stderr)
            return 2
        breaches = [r for r in rows if r["monthly_usd"] > args.budget_monthly_usd]
        if breaches:
            names = ", ".join(f"{b['slug']} ({fmt_usd(b['monthly_usd'])}/mo)" for b in breaches)
            print(f"\nBUDGET GATE FAILED (> {fmt_usd(args.budget_monthly_usd)}/mo): {names}", file=sys.stderr)
            return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
