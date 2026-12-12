import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import flow_cost_cli as cli


class TestFlowCostCLI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = cli.load_platforms(ROOT / "data" / "workflow-pricing-2026-12.json")
        cls.platforms = cls.data["platforms"]
        cls.by_slug = {p["slug"]: p for p in cls.platforms}

    def test_1_dataset_integrity(self):
        self.assertEqual(len(self.platforms), 12)
        for slug in ("n8n-self-hosted-vultr", "n8n-self-hosted-hetzner", "n8n-cloud", "make-core", "make-pro", "zapier-professional"):
            self.assertIn(slug, self.by_slug)

    def test_2_default_10k_benchmark_matches_site(self):
        hetzner = cli.calc_platform_cost(self.by_slug["n8n-self-hosted-hetzner"], 10000, 5, 1, 2, False, True, False, self.platforms)
        vultr = cli.calc_platform_cost(self.by_slug["n8n-self-hosted-vultr"], 10000, 5, 1, 2, False, True, False, self.platforms)
        n8n_cloud = cli.calc_platform_cost(self.by_slug["n8n-cloud"], 10000, 5, 1, 2, False, True, False, self.platforms)
        make_core = cli.calc_platform_cost(self.by_slug["make-core"], 10000, 5, 1, 2, False, True, False, self.platforms)
        zap_pro = cli.calc_platform_cost(self.by_slug["zapier-professional"], 10000, 5, 1, 2, False, True, False, self.platforms)

        self.assertEqual(hetzner["monthly_usd"], 5.0)
        self.assertEqual(vultr["monthly_usd"], 12.0)
        self.assertEqual(n8n_cloud["monthly_usd"], 50.0)
        self.assertEqual(make_core["units"], 87280.0)
        self.assertEqual(make_core["monthly_usd"], 107.0)
        self.assertEqual(zap_pro["units"], 80000.0)
        self.assertEqual(zap_pro["monthly_usd"], 489.0)

    def test_3_make_polling_tax_removed_with_webhooks(self):
        with_poll = cli.calc_platform_cost(self.by_slug["make-core"], 10000, 5, 1, 2, False, True, False, self.platforms)
        with_wh = cli.calc_platform_cost(self.by_slug["make-core"], 10000, 5, 1, 2, True, True, False, self.platforms)
        self.assertEqual(with_poll["monthly_usd"], 107.0)
        self.assertEqual(with_wh["units"], 70000.0)
        self.assertEqual(with_wh["monthly_usd"], 68.0)

    def test_4_make_core_300k_cap_escalates_to_make_pro(self):
        res = cli.calc_platform_cost(self.by_slug["make-core"], 60000, 5, 1, 0, True, True, False, self.platforms)
        self.assertGreater(res["units"], 300000)
        self.assertIn("Core capped at 300K", res["tier_spec"])

    def test_5_self_hosted_ops_allowance_and_scaling(self):
        base = cli.calc_platform_cost(self.by_slug["n8n-self-hosted-vultr"], 50000, 5, 1, 0, True, True, False, self.platforms)
        ops = cli.calc_platform_cost(self.by_slug["n8n-self-hosted-vultr"], 50000, 5, 1, 0, True, True, True, self.platforms)
        self.assertEqual(base["monthly_usd"], 24.0)
        self.assertEqual(ops["monthly_usd"], 61.5)
        self.assertEqual(ops["ops_usd"], 37.5)

    def test_6_ci_budget_gate_exit_code_2(self):
        proc = subprocess.run(
            [sys.executable, str(ROOT / "flow_cost_cli.py"), "--runs", "10000", "--compare", "zapier-professional", "--budget-monthly-usd", "100", "--json"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 2)
        parsed = json.loads(proc.stdout)
        self.assertEqual(parsed["results"][0]["monthly_usd"], 489.0)

    def test_7_gen_docker_creates_postgres16_redis7_and_crypto_secrets(self):
        with tempfile.TemporaryDirectory() as tmp:
            rc = cli.main(["--gen-docker", "--out-dir", tmp, "--domain", "flow.acme.dev", "--email", "sre@acme.dev", "--mode", "queue", "--workers", "3"])
            self.assertEqual(rc, 0)
            dc = (Path(tmp) / "docker-compose.yml").read_text(encoding="utf-8")
            env = (Path(tmp) / ".env").read_text(encoding="utf-8")
            caddy = (Path(tmp) / "Caddyfile").read_text(encoding="utf-8")
            self.assertIn("postgres:16-alpine", dc)
            self.assertIn("redis:7-alpine", dc)
            self.assertIn("EXECUTIONS_MODE=queue", dc)
            self.assertIn("--scale n8n-worker=3", dc)
            self.assertIn("N8N_DOMAIN=flow.acme.dev", env)
            self.assertIn("N8N_ENCRYPTION_KEY=", env)
            self.assertIn("flush_interval -1", caddy)


if __name__ == "__main__":
    unittest.main()
