#!/usr/bin/env python3
"""GitHub Actions monitor for the TB520FU kernel workflow (pure stdlib).

Watches a ``macos-kernel.yml`` run on the ``tb520fu`` ref. If the run queues for
longer than ``--queue-limit`` seconds without a macOS runner picking it up, the
run is cancelled and a fresh one is dispatched (bounded by ``--max-attempts``).
When a run completes successfully the artifact whose name starts with
``--artifact-prefix`` is downloaded and verified with ``zipfile.testzip()``.

Token resolution order (the token is never printed or logged):
  1. ``GH_TOKEN`` / ``GITHUB_TOKEN`` environment variables
  2. ``--gcm`` path, when given, to ``git-credential-manager``
  3. ``git-credential-manager`` (or ``-core``) found on ``PATH``
  4. ``git credential fill``

``--dry-run`` prints the resolved configuration and the target API URLs and
exits 0 without any network request or credential lookup.

Exit codes: 0 artifact downloaded and verified; 1 run failed, wrong revision or
no artifact; 2 total time limit reached; 3 maximum dispatch attempts reached.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Sequence

API_ROOT = "https://api.github.com"
DEFAULT_REPO = "2333ok/UniXNU-tb710fu"
DEFAULT_REF = "tb520fu"
DEFAULT_WORKFLOW = "macos-kernel.yml"
DEFAULT_ARTIFACT_PREFIX = "tb710fu-prelink-"
KERNEL_JOB = "kernel"
USER_AGENT = "tb520fu-monitor-ci"


def parse_inputs(pairs: Sequence[str]) -> dict[str, str]:
    inputs: dict[str, str] = {}
    for item in pairs:
        if "=" not in item:
            raise SystemExit(f"--input must be key=value, got {item!r}")
        key, value = item.split("=", 1)
        if not key:
            raise SystemExit(f"--input key must not be empty: {item!r}")
        inputs[key] = value
    return inputs


def build_urls(repo: str, ref: str, workflow: str) -> dict[str, str]:
    base = f"{API_ROOT}/repos/{repo}"
    wf = urllib.parse.quote(workflow, safe="")
    branch = urllib.parse.quote(ref, safe="")
    return {
        "dispatch": f"{base}/actions/workflows/{wf}/dispatches",
        "runs": f"{base}/actions/workflows/{wf}/runs?branch={branch}&per_page=10",
        "run": f"{base}/actions/runs/{{run_id}}",
        "jobs": f"{base}/actions/runs/{{run_id}}/jobs",
        "cancel": f"{base}/actions/runs/{{run_id}}/cancel",
        "artifacts": f"{base}/actions/runs/{{run_id}}/artifacts",
        "artifact_zip": f"{base}/actions/artifacts/{{artifact_id}}/zip",
    }


def resolve_token(gcm: str | None) -> str:
    env = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if env:
        return env.strip()
    if gcm:
        path = shutil.which(gcm) or (gcm if Path(gcm).is_file() else None)
        if not path:
            raise SystemExit(f"--gcm executable not found: {gcm}")
        return _credential_from([path, "get"])
    for name in ("git-credential-manager", "git-credential-manager-core"):
        found = shutil.which(name)
        if found:
            return _credential_from([found, "get"])
    return _credential_from(["git", "credential", "fill"])


def _credential_from(command: list[str]) -> str:
    try:
        proc = subprocess.run(command, input="protocol=https\nhost=github.com\n\n",
                              capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise SystemExit(f"credential helper failed: {exc}") from exc
    fields = dict(line.split("=", 1) for line in proc.stdout.splitlines() if "=" in line)
    password = fields.get("password", "").strip()
    if not password:
        raise SystemExit("no GitHub token available from the credential helper")
    return password


class Client:
    def __init__(self, token: str, repo: str):
        self._token = token
        self.repo = repo

    def _headers(self) -> dict[str, str]:
        return {"Authorization": "Bearer " + self._token,
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
                "User-Agent": USER_AGENT}

    def api(self, path: str, method: str = "GET", body: dict | None = None):
        req = urllib.request.Request(API_ROOT + path, method=method,
                                     data=json.dumps(body).encode() if body is not None else None,
                                     headers=self._headers())
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                raw = resp.read().decode()
                return resp.status, (json.loads(raw) if raw else None)
        except urllib.error.HTTPError as exc:
            return exc.code, exc.read().decode(errors="replace")[:400]
        except (urllib.error.URLError, OSError, ValueError) as exc:
            return -1, str(exc)[:200]

    def download_artifact(self, artifact_id: int, out_path: Path) -> int:
        url = f"{API_ROOT}/repos/{self.repo}/actions/artifacts/{artifact_id}/zip"

        class NoAuthRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, req, fp, code, msg, headers, newurl):
                new_req = super().redirect_request(req, fp, code, msg, headers, newurl)
                if new_req is not None and "Authorization" in new_req.headers:
                    del new_req.headers["Authorization"]
                return new_req

        opener = urllib.request.build_opener(NoAuthRedirect())
        req = urllib.request.Request(url, headers=self._headers())
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with opener.open(req, timeout=180) as resp, open(out_path, "wb") as fh:
            while True:
                chunk = resp.read(1024 * 1024)
                if not chunk:
                    break
                fh.write(chunk)
        with zipfile.ZipFile(out_path) as archive:
            bad = archive.testzip()
            if bad is not None:
                raise RuntimeError(f"corrupt zip member: {bad}")
        return out_path.stat().st_size


class Monitor:
    def __init__(self, args: argparse.Namespace, token: str | None, log):
        self.args = args
        self.log = log
        self.client = Client(token, args.repo) if token else None
        self.urls = build_urls(args.repo, args.ref, args.workflow)
        self.run_id: int | None = args.run_id
        self.t0 = time.time()
        self.seen: set[int] = set()
        self.attempt = 0
        self.cancelling = False
        self.cancel_requested_at = 0.0
        self.last_status = None
        self.in_progress_since: datetime | None = None
        self.last_hb = 0.0
        self.awaiting_since: float | None = None

    def _path(self, key: str, **kw) -> str:
        return self.urls[key].format(**kw)

    def workflow_runs(self) -> list[dict]:
        code, data = self.client.api(self._path("runs"))
        return data.get("workflow_runs", []) if code == 200 and isinstance(data, dict) else []

    def dispatch(self):
        return self.client.api(self._path("dispatch"), "POST",
                               {"ref": self.args.ref, "inputs": parse_inputs(self.args.input)})

    def find_new_run(self, since: datetime) -> dict | None:
        for _ in range(10):
            cands = [r for r in self.workflow_runs() if r["id"] not in self.seen
                     and _ts(r["created_at"]) >= since - timedelta(seconds=15)
                     and self._sha_ok(r)]
            if cands:
                return sorted(cands, key=lambda r: r["created_at"])[-1]
            time.sleep(3)
        return None

    def _sha_ok(self, run: dict) -> bool:
        expected = self.args.expected_sha
        return not expected or (run.get("head_sha") or "").startswith(expected.lower())

    def _kernel_job(self, jobs: dict | None) -> dict | None:
        return next((j for j in (jobs or {}).get("jobs", []) if j.get("name") == KERNEL_JOB), None)

    def step(self) -> int | None:
        """One polling iteration; returns an exit code when finished, else None."""
        if time.time() - self.t0 > self.args.total_limit:
            self.log("WARN total time limit reached")
            return 2
        run_id = self.run_id

        if run_id is None:
            if self.awaiting_since is not None and time.time() - self.awaiting_since < 120:
                found = self._discover()
                if found is None:
                    return None
                self._track(found)
                return None
            if self.attempt >= self.args.max_attempts:
                self.log(f"ERROR maximum dispatch attempts ({self.args.max_attempts}) reached")
                return 3
            code, _ = self.dispatch()
            self.attempt += 1
            self.log(f"EVENT dispatch #{self.attempt} -> HTTP {code}")
            if code not in (200, 201, 204):
                self.log(f"WARN dispatch rejected ({code}); retrying next poll")
                return None
            new_run = self.find_new_run(_now())
            if new_run is None:
                self.log("WARN no new run visible yet; discovering")
                self.awaiting_since = time.time()
                return None
            self._track(new_run)
            return None

        code, run = self.client.api(self._path("run", run_id=run_id))
        if code != 200 or not isinstance(run, dict):
            self.log(f"WARN get run {run_id} -> {code}")
            return None
        return self._observe(run)

    def _discover(self) -> dict | None:
        unseen = [r for r in self.workflow_runs() if r["id"] not in self.seen and self._sha_ok(r)]
        if not unseen:
            return None
        return sorted(unseen, key=lambda r: r["created_at"])[-1]

    def _track(self, run: dict) -> None:
        self.run_id = run["id"]
        self.seen.add(run["id"])
        self.awaiting_since = None
        self.cancelling = False
        self.last_status = None
        self.in_progress_since = None
        self.log(f"EVENT tracking run #{run.get('run_number')} ({run['id']}) sha={run.get('head_sha', '')[:8]} created={run.get('created_at')}")

    def _observe(self, run: dict) -> int | None:
        run_id = run["id"]
        status = run["status"]
        sha = (run.get("head_sha") or "")[:8]
        elapsed = (_now() - _ts(run["created_at"])).total_seconds()
        if not self._sha_ok(run):
            self.log(f"WARN run #{run.get('run_number')} head_sha {sha} != expected {self.args.expected_sha[:8]}")
        jcode, jobs = self.client.api(self._path("jobs", run_id=run_id))
        kernel_job = self._kernel_job(jobs if jcode == 200 and isinstance(jobs, dict) else None)
        runner = kernel_job.get("runner_name") if kernel_job else None
        kstatus = kernel_job.get("status") if kernel_job else None
        if status != self.last_status:
            self.log(f"EVENT run #{run.get('run_number')} ({run_id}, sha={sha}) {self.last_status or 'new'} -> {status} "
                     f"(kernel={kstatus}, runner={runner}) elapsed={int(elapsed)}s attempt={self.attempt}")
            self.last_status = status

        if status == "completed":
            return self._finish(run, kernel_job)

        kernel_running = bool(runner) or kstatus == "in_progress"
        if kernel_running:
            if self.in_progress_since is None:
                self.in_progress_since = _now()
                self.log(f"EVENT started run #{run.get('run_number')} runner={runner} waited={int(elapsed)}s attempt={self.attempt}")
            elif time.time() - self.last_hb > self.args.heartbeat:
                step = next((s["name"] for s in kernel_job.get("steps") or [] if s.get("status") == "in_progress"), "?")
                self.log(f"HB running run #{run.get('run_number')} runner={runner} step={step!r} "
                         f"ran_for={int((_now() - self.in_progress_since).total_seconds())}s")
                self.last_hb = time.time()
            return None

        if self.cancelling:
            if time.time() - self.cancel_requested_at > 90:
                self.log("WARN cancel still pending; re-issuing")
                self.client.api(self._path("cancel", run_id=run_id), "POST")
                self.cancel_requested_at = time.time()
            return None

        if time.time() - self.last_hb > self.args.heartbeat:
            self.log(f"HB queued run #{run.get('run_number')} status={status} kernel={kstatus} elapsed={int(elapsed)}s attempt={self.attempt}")
            self.last_hb = time.time()
        if elapsed >= self.args.queue_limit and self.attempt < self.args.max_attempts:
            code, _ = self.client.api(self._path("cancel", run_id=run_id), "POST")
            self.cancelling = True
            self.cancel_requested_at = time.time()
            self.log(f"EVENT queue timeout after {int(elapsed)}s without a runner -> cancel HTTP {code}")
        return None

    def _finish(self, run: dict, kernel_job: dict | None) -> int | None:
        run_id = run["id"]
        conclusion = run.get("conclusion")
        if self.cancelling and conclusion == "cancelled" and self.attempt < self.args.max_attempts:
            code, _ = self.dispatch()
            self.attempt += 1
            self.log(f"EVENT re-dispatch #{self.attempt} -> HTTP {code} (run #{run.get('run_number')} cancelled)")
            if code not in (200, 201, 204):
                self.cancelling = False
                return None
            new_run = self.find_new_run(_now())
            if new_run is None:
                self.log("WARN no new run visible after re-dispatch; discovering")
                self.awaiting_since = time.time()
                self.run_id = None
                self.seen.add(run_id)
            else:
                self.seen.add(run_id)
                self._track(new_run)
            return None

        self.log(f"EVENT done run #{run.get('run_number')} ({run_id}) conclusion={conclusion} attempts={self.attempt}")
        for s in (kernel_job or {}).get("steps", []):
            if s.get("conclusion") not in ("success", "skipped", None):
                self.log(f"  FAILED STEP [{s['number']}] {s['name']}: {s['conclusion']}")
        if not self._sha_ok(run):
            self.log(f"ERROR head_sha {run.get('head_sha')} does not match --expected-sha")
            return 1
        code, arts = self.client.api(self._path("artifacts", run_id=run_id))
        downloaded = None
        if code == 200 and isinstance(arts, dict):
            for art in arts.get("artifacts", []):
                self.log(f"  ARTIFACT {art['name']} id={art['id']} {art['size_in_bytes']} B expired={art.get('expired')}")
                if art["name"].startswith(self.args.artifact_prefix) and not art.get("expired"):
                    out = self.args.out_dir / f"{art['name']}.zip"
                    size = self.client.download_artifact(art["id"], out)
                    self.log(f"  DOWNLOADED {out} ({size} B, testzip PASS)")
                    downloaded = out
        if downloaded is None:
            self.log("ERROR no matching artifact found")
            return 1
        self.log(f"RESULT_ARTIFACT={downloaded}")
        self.log(f"RESULT_RUN_ID={run_id}")
        self.log(f"RESULT_CONCLUSION={conclusion}")
        return 0

    def run(self) -> int:
        if self.run_id is not None:
            self.seen.add(self.run_id)
        while True:
            code = self.step()
            if code is not None:
                return code
            time.sleep(self.args.poll)


def _ts(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _now() -> datetime:
    return datetime.now(timezone.utc)


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="monitor_ci.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--repo", default=DEFAULT_REPO, help=f"owner/repo (default {DEFAULT_REPO})")
    p.add_argument("--ref", default=DEFAULT_REF, help=f"branch or tag to dispatch (default {DEFAULT_REF})")
    p.add_argument("--workflow", default=DEFAULT_WORKFLOW, help=f"workflow file (default {DEFAULT_WORKFLOW})")
    p.add_argument("--input", action="append", default=[], metavar="KEY=VAL", help="workflow input (repeatable)")
    p.add_argument("--expected-sha", default=None, help="require this head SHA (prefix allowed) on the run")
    p.add_argument("--run-id", type=int, default=None, help="watch an existing run instead of dispatching")
    p.add_argument("--out-dir", type=Path, default=Path("artifacts"), help="download directory (default ./artifacts)")
    p.add_argument("--artifact-prefix", default=DEFAULT_ARTIFACT_PREFIX)
    p.add_argument("--queue-limit", type=int, default=60, help="seconds queued without a runner before cancel (default 60)")
    p.add_argument("--poll", type=int, default=15, help="seconds between polls (default 15)")
    p.add_argument("--max-attempts", type=int, default=80)
    p.add_argument("--total-limit", type=int, default=7200, help="overall seconds before giving up (default 7200)")
    p.add_argument("--heartbeat", type=int, default=120, help="seconds between progress heartbeats (default 120)")
    p.add_argument("--log-file", type=Path, default=None, help="append log lines to this file as well")
    p.add_argument("--gcm", default=None, help="path to git-credential-manager (optional)")
    p.add_argument("--dry-run", action="store_true", help="print configuration and API URLs, then exit 0")
    args = p.parse_args(argv)
    parse_inputs(args.input)  # validate early
    return args


def make_logger(log_file: Path | None):
    secret_holder = [""]

    def redact(text: str) -> str:
        return text.replace(secret_holder[0], "***") if secret_holder[0] else text

    def log(message: str) -> None:
        line = time.strftime("[%H:%M:%S UTC]", time.gmtime()) + " " + redact(message)
        print(line, flush=True)
        if log_file is not None:
            try:
                with open(log_file, "a", encoding="utf-8") as fh:
                    fh.write(line + "\n")
            except OSError:
                pass

    log.secret = secret_holder  # type: ignore[attr-defined]
    return log


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    inputs = parse_inputs(args.input)
    urls = build_urls(args.repo, args.ref, args.workflow)
    if args.dry_run:
        config = {
            "repo": args.repo, "ref": args.ref, "workflow": args.workflow, "inputs": inputs,
            "expected_sha": args.expected_sha, "run_id": args.run_id, "out_dir": str(args.out_dir),
            "artifact_prefix": args.artifact_prefix, "queue_limit": args.queue_limit, "poll": args.poll,
            "max_attempts": args.max_attempts, "total_limit": args.total_limit,
            "dispatch_body": {"ref": args.ref, "inputs": inputs},
            "api_urls": urls,
        }
        print(json.dumps(config, indent=2))
        print("DRY RUN: no network request sent, no credential lookup performed")
        return 0
    log = make_logger(args.log_file)
    token = resolve_token(args.gcm)
    log.secret[0] = token  # type: ignore[attr-defined]
    log(f"MONITOR start repo={args.repo} ref={args.ref} workflow={args.workflow} inputs={inputs} "
        f"expected_sha={(args.expected_sha or '')[:8]} run_id={args.run_id}")
    try:
        return Monitor(args, token, log).run()
    except (RuntimeError, urllib.error.URLError, OSError) as exc:
        log(f"ERROR {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
