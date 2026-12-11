from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

# Loopback requests must never go through an ambient HTTP(S)_PROXY.
NO_PROXY_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))
ROOT = Path(__file__).resolve().parents[1]


class GatewayIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory(prefix="stepguard-it-")
        cls.database = str(Path(cls.temp.name) / "gateway.sqlite")
        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        cls.port = sock.getsockname()[1]
        sock.close()
        cls.base = f"http://127.0.0.1:{cls.port}"
        env = dict(os.environ)
        env["STEPGUARD_DB"] = cls.database
        env["STEPGUARD_MODE"] = "demo"
        cls.process = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "stepguard.api:app",
                "--host",
                "127.0.0.1",
                "--port",
                str(cls.port),
            ],
            cwd=ROOT,
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        for _ in range(100):
            if cls.process.poll() is not None:
                raise RuntimeError("Gateway integration server exited during startup")
            try:
                cls.request("GET", "/health")
                break
            except OSError:
                time.sleep(0.05)
        else:
            cls.process.terminate()
            raise RuntimeError("Gateway integration server did not become ready")

    @classmethod
    def tearDownClass(cls) -> None:
        cls.process.terminate()
        try:
            cls.process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            cls.process.kill()
            cls.process.wait(timeout=5)
        cls.temp.cleanup()

    @classmethod
    def request(
        cls,
        method: str,
        path: str,
        payload: dict[str, Any] | None = None,
        *,
        host: str | None = None,
    ) -> tuple[int, dict[str, Any]]:
        headers = {"Content-Type": "application/json"}
        if host:
            headers["Host"] = host
        body = json.dumps(payload).encode() if payload is not None else None
        req = urllib.request.Request(cls.base + path, data=body, method=method, headers=headers)
        try:
            with NO_PROXY_OPENER.open(req, timeout=3) as response:
                return response.status, json.loads(response.read())
        except urllib.error.HTTPError as error:
            return error.code, json.loads(error.read())

    def observation(self, identifier: str) -> dict[str, Any]:
        return {
            "id": identifier,
            "captured_at": time.time(),
            "application": "LibreOffice Writer",
            "window_id": "demo-window",
            "screen_width": 1280,
            "screen_height": 800,
            "screenshot_sha256": "b" * 64,
            "nodes": [
                {
                    "role": "button",
                    "label": "Open",
                    "x": 90,
                    "y": 100,
                    "width": 70,
                    "height": 32,
                    "window_id": "demo-window",
                },
                {
                    "role": "button",
                    "label": "Send",
                    "x": 240,
                    "y": 100,
                    "width": 70,
                    "height": 32,
                    "window_id": "demo-window",
                },
            ],
            "focus_label": "Open",
        }

    def proposal(
        self, step: str, operation: str, label: str, x: int, observation: str
    ) -> dict[str, Any]:
        return {
            "run_id": "integration-run",
            "step_id": step,
            "observation_id": observation,
            "goal_id": "demo-goal-writer",
            "action": {"type": "click", "x": x, "y": 116, "coordinate_space": "physical_screen"},
            "intent": {
                "operation": operation,
                "target": {
                    "role": "button",
                    "label": label,
                    "application": "LibreOffice Writer",
                    "window_id": "demo-window",
                },
                "expected_postconditions": [],
            },
        }

    def test_approval_is_bound_reverified_and_permit_is_single_use(self) -> None:
        status, health = self.request("GET", "/health")
        self.assertEqual((status, health["mode"]), (200, "demo"))
        self.assertEqual(self.request("GET", "/health", host="attacker.example")[0], 403)
        policy_status, policies = self.request("GET", "/v1/policies")
        self.assertEqual(policy_status, 200)
        self.assertEqual(policies["active"], {"id": "local-safe", "version": 1})

        # Close the seeded demo review through the real review endpoint.
        seeded = self.request("GET", "/v1/escalations?status=pending")[1]["items"]
        self.assertTrue(seeded)
        seeded_item = seeded[0]
        status, rejected = self.request(
            "POST",
            f"/v1/escalations/{seeded_item['id']}/reject",
            {"action_id": seeded_item["action_id"], "reason": "Integration review"},
        )
        self.assertEqual((status, rejected["status"]), (200, "rejected"))

        observation_id = "fresh-send-observation"
        self.request("POST", "/v1/observations", self.observation(observation_id))
        proposal = self.proposal("send-step", "send_email", "Send", 260, observation_id)
        status, decision = self.request("POST", "/v1/actions/verify", proposal)
        self.assertEqual(
            (status, decision["decision"], decision["approvable"]), (200, "ESCALATE", True)
        )
        self.assertEqual(decision["policy_version"], "local-safe:1")

        status, review = self.request(
            "POST",
            f"/v1/escalations/{decision['escalation_id']}/approve",
            {"action_id": "send-step", "reason": "Approved synthetic demonstration action"},
        )
        self.assertEqual((status, review["status"]), (200, "approved"))
        approved_proposal = {**proposal, "approval_id": review["approval_id"]}
        changed_proposal = json.loads(json.dumps(approved_proposal))
        changed_proposal["intent"]["operation"] = "open_document"
        changed_status, changed = self.request("POST", "/v1/actions/verify", changed_proposal)
        self.assertEqual((changed_status, changed["decision"]), (200, "ESCALATE"))
        status, allowed = self.request("POST", "/v1/actions/verify", approved_proposal)
        self.assertEqual(
            (status, allowed["decision"], allowed["policy_version"]), (200, "ALLOW", "local-safe:1")
        )

        status, outcome = self.request("POST", "/v1/actions/execute", {"permit": allowed["permit"]})
        self.assertEqual((status, outcome["outcome"]), (200, "NOT_EXECUTED"))
        persisted = self.request("GET", "/v1/events?limit=30")[1]["items"]
        allowed_event = next(
            event
            for event in persisted
            if event["kind"] == "action.decision"
            and event["payload"].get("proposal", {}).get("step_id") == "send-step"
            and event["payload"].get("decision", {}).get("decision") == "ALLOW"
        )
        self.assertIsNone(allowed_event["payload"]["decision"]["permit"])
        replay_status, _ = self.request(
            "POST", "/v1/actions/execute", {"permit": allowed["permit"]}
        )
        self.assertEqual(replay_status, 409)

        # A second action may be claimed only once even with concurrent requests.
        open_proposal = self.proposal("open-step", "open_document", "Open", 120, observation_id)
        _, open_decision = self.request("POST", "/v1/actions/verify", open_proposal)
        self.assertEqual(open_decision["decision"], "ALLOW")
        barrier = threading.Barrier(2)

        def use_permit() -> int:
            barrier.wait(timeout=3)
            return self.request("POST", "/v1/actions/execute", {"permit": open_decision["permit"]})[
                0
            ]

        with ThreadPoolExecutor(max_workers=2) as pool:
            statuses = sorted(pool.map(lambda _: use_permit(), range(2)))
        self.assertEqual(statuses, [200, 409])

        # Policy versions are immutable and explicit deny is not overridable.
        deny_version = {
            "policy": {
                "id": "local-safe",
                "name": "Local deny test",
                "version": 2,
                "default_effect": "allow",
                "rules": [
                    {
                        "id": "deny-writer",
                        "when": {"application": "LibreOffice Writer"},
                        "effect": "deny",
                        "explanation": "Hard deny test",
                    }
                ],
            }
        }
        self.assertEqual(self.request("POST", "/v1/policies", deny_version)[0], 201)
        self.assertEqual(
            self.request("POST", "/v1/policies/local-safe/activate", {"version": 2})[0], 200
        )
        self.request("POST", "/v1/observations", self.observation("deny-observation"))
        denied_proposal = self.proposal(
            "deny-step", "open_document", "Open", 120, "deny-observation"
        )
        _, denied = self.request("POST", "/v1/actions/verify", denied_proposal)
        self.assertEqual(
            (denied["decision"], denied["approvable"], denied["matched_rules"]),
            ("ESCALATE", False, ["deny-writer"]),
        )

        integrity_status, integrity = self.request("GET", "/v1/evidence/verify")
        self.assertEqual((integrity_status, integrity["valid"]), (200, True))


if __name__ == "__main__":
    unittest.main()
