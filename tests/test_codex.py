"""Run with python3 tests/test_codex.py. All judgments use a local test server."""
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class Jev(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.requests.append(data)
        answers = {}
        for name, question in data["questions"].items():
            if question["type"] == "score":
                answers[name] = {"score": 3}
            elif question["type"] == "choice":
                keys = question["criteria"]
                choice = "good" if "good" in keys else "none"
                answers[name] = {"choice": choice, "probabilities": {k: int(k == choice) for k in keys}}
            else:
                answers[name] = {"noul": int(name in ("deletes", "plan_only"))}
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps({"answers": answers, "model": data["model"]}).encode())


class Codex(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Jev)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.addClassCleanup(cls.server.server_close)
        cls.addClassCleanup(cls.server.shutdown)

    def setUp(self):
        self.server.requests = []
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.project = self.home / "project"
        self.project.mkdir()
        self.settings = self.home / "sensibility.json"
        self.env = dict(HOME=temp.name, CODEX_HOME=temp.name, PATH=os.environ["PATH"], TYPESAFE_API_KEY="test",
                        TYPESAFE_BASE_URL=f"http://127.0.0.1:{self.server.server_port}")
        transcript = self.home / "session.jsonl"
        events = [
            {"type": "task_started", "turn_id": "one"},
            {"type": "user_message", "message": "earlier message"},
            {"type": "task_started", "turn_id": "two"},
            {"type": "item_completed", "turn_id": "two", "item": {
                "type": "UserMessage", "content": [{"type": "text", "text": "current request"}]}},
        ]
        transcript.write_text("".join(json.dumps({"type": "event_msg", "payload": e}) + "\n" for e in events))
        self.event = dict(session_id="abc", turn_id="two", transcript_path=str(transcript),
                          tool_input={"command": "test command"}, last_assistant_message="test reply")

    def run_script(self, path, *args, event=None):
        return subprocess.run([sys.executable, "-I", "-B", ROOT / path, *args],
                              input=json.dumps(event), env=self.env, cwd=self.project, check=True,
                              capture_output=True, text=True, timeout=10).stdout

    def hook(self, name, **kwargs):
        script = "sensibility-stop-finish" if name == "Stop" else "sensibility-pretooluse-risk"
        out = self.run_script("hooks/" + script, "--codex",
                              event=dict(self.event, hook_event_name=name, **kwargs))
        return json.loads(out) if out else None

    def test_gates_require_explicit_user_settings(self):
        self.env["CLAUDE_PLUGIN_OPTION_BASH_GATE"] = "true"
        for config in [None, "bad json", '{"bash_gate":"false","stop_gate":1}']:
            if config:
                self.settings.write_text(config)
            self.assertIsNone(self.hook("PreToolUse"))
            self.assertIsNone(self.hook("Stop"))
        self.assertFalse(self.server.requests)

    def test_risk_denies_and_finish_continues_once(self):
        self.settings.write_text('{"bash_gate":true,"stop_gate":true}')
        risk = self.hook("PreToolUse")["hookSpecificOutput"]
        self.assertEqual(risk["permissionDecision"], "deny")
        self.assertEqual(self.hook("Stop")["decision"], "block")
        self.assertIsNone(self.hook("Stop", stop_hook_active=True))
        self.assertIsNone(self.hook("Stop", turn_id="three"))
        self.assertEqual([r["state"]["prompt"] for r in self.server.requests], ["current request"] * 2)
        self.assertNotIn("current request", (self.home / "sensibility/judgments.jsonl").read_text())

    def test_batteries_and_takeaways(self):
        project = self.project / ".codex/sensibility/batteries"
        project.mkdir(parents=True)
        (project / "risk.json").write_text("{}")
        user = self.home / "sensibility/batteries"
        user.mkdir(parents=True)
        (user / "local.json").write_bytes((ROOT / "batteries/clarity.json").read_bytes())
        judge = "skills/judge/scripts/judge.py"
        listing = self.run_script(judge, "--codex", "--list")
        self.assertIn("risk\tIGNORED", listing)
        self.assertIn("local\tuser", listing)
        self.assertFalse(self.server.requests)
        result = self.run_script(judge, "--codex", "local", "--state", '{"text":"demo"}')
        self.assertIn("actionable", json.loads(result)["answers"])
        (self.project / "example.md").write_text("This example has enough words to form a single chunk.")
        result = self.run_script("skills/takeaways/scripts/takeaways.py", "example.md", "goal")
        self.assertIn("kept: 1 of 1", result)

    def test_which_uses_enabled_codex_skills_without_claude_counts(self):
        exe = self.home / "codex"
        exe.write_text("""#!/usr/bin/env python3
import json, sys
for line in sys.stdin:
    req = json.loads(line)
    if req["method"] == "skills/list":
        skills = [dict(name=k, enabled=k!="hidden", description="A skill.") for k in
                  ("good", "hidden", "app:other", "sensibility:which")]
        print(json.dumps({"id": req["id"], "result": {"data": [{"skills": skills}]}}), flush=True)
""")
        exe.chmod(0o700)
        self.env["PATH"] = str(self.home) + os.pathsep + self.env["PATH"]
        result = self.run_script("skills/which/scripts/which.py", "--codex", "do this")
        self.assertEqual(result.splitlines(), ["$good do this", "why: A skill."])
        choices = self.server.requests[0]["questions"].values()
        self.assertEqual({k for q in choices for k in q["criteria"]}, {"good", "app:other", "none"})


if __name__ == "__main__":
    unittest.main()
