"""Headless CI Regression Runner & JUnit XML / Baseline Diff Exporter.

Executes any set of protocol AI agents directly in-process (real hardware or explicit
virtual_loopback), compares results against an optional baseline JSON report, and writes
standard JUnit XML for Jenkins / GitHub Actions / GitLab CI gates.

Usage examples:
  python backend/ci_runner.py --headless-ci --agent uart,adc --mode real --junit-out ci_report.xml
  python backend/ci_runner.py --headless-ci --agent uart --mode virtual_loopback --port loop:// --junit-out ci.xml
"""

import argparse
import asyncio
import importlib.util
import json
import os
import sys
import time
import xml.etree.ElementTree as ET
from typing import Any, Dict, List, Optional

BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
AGENTS_DIR = os.path.join(BACKEND_DIR, "agents")

if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

AGENT_SLUGS = {
    "uart": "uart-ai-agent",
    "spi": "spi-ai-agent",
    "i2c": "i2c-ai-agent",
    "can": "can-ai-agent",
    "gpio": "gpio-ai-agent",
    "ethernet": "ethernet-ai-agent",
    "usb": "usb-ai-agent",
    "pcie": "pcie-ai-agent",
    "emmc": "emmc-ai-agent",
    "hdmi": "hdmi-ai-agent",
    "edp": "edp-ai-agent",
    "tft": "tft-ai-agent",
    "adc": "adc-ai-agent",
    "dac": "dac-ai-agent",
    "pwm": "pwm-ai-agent",
}

PURGE_MODULES = [
    "llm_service", "rule_engine", "serial_discovery", "learning_loop",
    "spi_discovery", "uart_executor", "spi_executor", "i2c_executor",
    "can_executor", "gpio_executor", "ethernet_executor", "usb_executor",
    "pcie_executor", "emmc_executor", "hdmi_executor", "edp_executor", "tft_executor",
    "adc_executor", "dac_executor", "pwm_executor", "knowledge_base",
]


def _load_agent_module(slug: str):
    dir_name = AGENT_SLUGS.get(slug.lower())
    if not dir_name:
        raise ValueError(f"Unknown agent slug '{slug}'. Valid: {', '.join(sorted(AGENT_SLUGS))}")

    agent_backend = os.path.join(AGENTS_DIR, dir_name, "backend")
    main_py = os.path.join(agent_backend, "main.py")
    if not os.path.exists(main_py):
        raise FileNotFoundError(f"Agent entrypoint missing: {main_py}")

    for mod_name in list(sys.modules.keys()):
        if mod_name.split(".")[0] in PURGE_MODULES:
            del sys.modules[mod_name]

    if agent_backend not in sys.path:
        sys.path.insert(0, agent_backend)

    orig_cwd = os.getcwd()
    os.chdir(agent_backend)
    try:
        spec = importlib.util.spec_from_file_location(f"ci_agent_{slug.lower()}", main_py)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod, agent_backend
    finally:
        os.chdir(orig_cwd)


async def _run_single_agent(
    slug: str,
    mode: str,
    port: str,
    baud: int,
    ssh_host: Optional[str] = None,
) -> Dict[str, Any]:
    start_t = time.time()
    mod, agent_backend = _load_agent_module(slug)
    orig_cwd = os.getcwd()
    os.chdir(agent_backend)
    try:
        await mod.kb_db.init_db()
        framework_agent = getattr(mod, "agent", None)
        if framework_agent is not None and hasattr(framework_agent, "spec"):
            # Agents built on backend/core expose an IPAgent instance.
            from core.agent import PipelineRun
            await mod.llm_svc.check_health()
            req = framework_agent.spec.run_request_model(mode=mode, port=port, baud=baud, ssh_host=ssh_host)
            run = PipelineRun(framework_agent, req)
            run.is_running = True
            await run.run()
            return {
                "agent": slug.upper(),
                "duration_s": round(time.time() - start_t, 3),
                "summary": dict(framework_agent.counters),
                "tests": list(framework_agent.executed_tests),
                "analysis": dict(framework_agent.last_analysis),
            }
        if slug in ("hdmi", "edp", "tft"):
            req = mod.RunRequest(mode=mode, port=port, ssh_host=ssh_host)
            pm = mod.PipelineManager(req)
        elif slug == "spi":
            req = mod.RunRequest(mode=mode, port=port, baud=baud, ssh_host=ssh_host)
            pm = mod.PipelineManager(req)
        elif slug == "i2c":
            pm = mod.PipelineManager(mode=mode, speed_hz=400000, slave_address=0x50, port=port, baud=baud, ssh_host=ssh_host)
        else:
            pm = mod.PipelineManager(mode=mode, port=port, baud=baud, ssh_host=ssh_host)

        await pm.run_full_pipeline()
        summary = dict(getattr(mod, "_result_counters", {}))
        tests = list(getattr(mod, "_executed_tests", []))
        analysis = dict(getattr(mod, "_last_analysis", {}))
        return {
            "agent": slug.upper(),
            "duration_s": round(time.time() - start_t, 3),
            "summary": summary,
            "tests": tests,
            "analysis": analysis,
        }
    finally:
        os.chdir(orig_cwd)


def compute_baseline_diff(current_report: Dict[str, Any], baseline_path: str) -> Dict[str, Any]:
    with open(baseline_path, "r", encoding="utf-8") as f:
        baseline = json.load(f)

    base_map: Dict[str, str] = {}
    for ag in baseline.get("agents", []):
        slug = ag.get("agent", "")
        for t in ag.get("tests", []):
            base_map[f"{slug}:{t.get('id')}"] = t.get("status", "UNKNOWN")

    new_failures: List[str] = []
    fixed_tests: List[str] = []
    new_blocked: List[str] = []
    unchanged = 0

    for ag in current_report.get("agents", []):
        slug = ag.get("agent", "")
        for t in ag.get("tests", []):
            key = f"{slug}:{t.get('id')}"
            cur_s = t.get("status", "UNKNOWN")
            prev_s = base_map.get(key)
            if prev_s is None:
                continue
            if prev_s == cur_s:
                unchanged += 1
            elif cur_s == "FAIL" and prev_s != "FAIL":
                new_failures.append(f"{key} ({prev_s} -> FAIL)")
            elif prev_s in ("FAIL", "BLOCKED") and cur_s == "PASS":
                fixed_tests.append(f"{key} ({prev_s} -> PASS)")
            elif cur_s == "BLOCKED" and prev_s == "PASS":
                new_blocked.append(f"{key} (PASS -> BLOCKED)")

    return {
        "baseline_file": baseline_path,
        "new_failures": new_failures,
        "fixed_tests": fixed_tests,
        "new_blocked": new_blocked,
        "unchanged_count": unchanged,
    }


def build_junit_xml(report: Dict[str, Any]) -> ET.ElementTree:
    root = ET.Element("testsuites", name="MCU-BSP-Validation-CI")
    total_tests = 0
    total_failures = 0
    total_skipped = 0
    total_time = 0.0

    for ag in report.get("agents", []):
        slug = ag.get("agent", "UNKNOWN")
        tests = ag.get("tests", [])
        dur = float(ag.get("duration_s", 0.0))
        fails = sum(1 for t in tests if t.get("status") == "FAIL")
        skips = sum(1 for t in tests if t.get("status") == "BLOCKED")
        total_tests += len(tests)
        total_failures += fails
        total_skipped += skips
        total_time += dur

        ts = ET.SubElement(
            root,
            "testsuite",
            name=f"{slug}_Validation",
            tests=str(len(tests)),
            failures=str(fails),
            skipped=str(skips),
            time=f"{dur:.3f}",
        )
        for t in tests:
            dur_str = str(t.get("duration", "0ms")).rstrip("ms")
            try:
                sec = float(dur_str) / 1000.0
            except ValueError:
                sec = 0.0
            tc_el = ET.SubElement(
                ts,
                "testcase",
                classname=f"mcu.validation.{slug.lower()}",
                name=f"{t.get('id', 'TC')} - {t.get('name', '')}".strip(),
                time=f"{sec:.4f}",
            )
            st = t.get("status", "UNKNOWN")
            if st == "FAIL":
                fail_el = ET.SubElement(
                    tc_el,
                    "failure",
                    type="ValidationAssertionError",
                    message=t.get("reasoning") or "Validation failed",
                )
                fail_el.text = f"raw_log={t.get('raw_log', '')}\nexecution_mode={t.get('execution_mode', '')}"
            elif st == "BLOCKED":
                ET.SubElement(
                    tc_el,
                    "skipped",
                    type="BLOCKED_NO_HARDWARE",
                    message=t.get("reasoning") or t.get("raw_log") or "Physical hardware unavailable",
                )

    root.set("tests", str(total_tests))
    root.set("failures", str(total_failures))
    root.set("skipped", str(total_skipped))
    root.set("time", f"{total_time:.3f}")
    return ET.ElementTree(root)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Headless MCU Validation CI Runner")
    parser.add_argument("--headless-ci", action="store_true", help="Run in headless CI mode")
    parser.add_argument("--agent", default="uart", help="Comma-separated agent slugs or 'all'")
    parser.add_argument("--mode", default="real", choices=["real", "virtual_loopback"], help="Execution mode")
    parser.add_argument("--port", default="AUTO", help="COM port or loop://")
    parser.add_argument("--baud", default=115200, type=int, help="Baud rate")
    parser.add_argument("--ssh-host", default=None, help="Optional user@host for target SSH tests")
    parser.add_argument("--junit-out", default=None, help="Write JUnit XML report to path")
    parser.add_argument("--json-out", default=None, help="Write JSON report to path")
    parser.add_argument("--baseline-json", default=None, help="Compare against baseline JSON report")
    parser.add_argument("--fail-on-blocked", action="store_true", help="Exit non-zero if hardware is blocked")
    args = parser.parse_args(argv)

    slugs = (
        sorted(AGENT_SLUGS.keys())
        if args.agent.strip().lower() == "all"
        else [s.strip().lower() for s in args.agent.split(",") if s.strip()]
    )

    async def _run_all():
        results = []
        for s in slugs:
            res = await _run_single_agent(s, args.mode, args.port, args.baud, ssh_host=args.ssh_host)
            results.append(res)
        return results

    agent_reports = asyncio.run(_run_all())
    totals = {
        "passed": sum(int(r["summary"].get("passed", 0)) for r in agent_reports),
        "failed": sum(int(r["summary"].get("failed", 0)) for r in agent_reports),
        "blocked": sum(int(r["summary"].get("blocked", 0)) for r in agent_reports),
        "total": sum(int(r["summary"].get("total", 0)) for r in agent_reports),
    }

    report: Dict[str, Any] = {
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "mode": args.mode,
        "port": args.port,
        "totals": totals,
        "agents": agent_reports,
    }

    if args.baseline_json and os.path.exists(args.baseline_json):
        report["diff"] = compute_baseline_diff(report, args.baseline_json)

    if args.json_out:
        out_dir = os.path.dirname(os.path.abspath(args.json_out))
        os.makedirs(out_dir, exist_ok=True)
        with open(args.json_out, "w", encoding="utf-8") as jf:
            json.dump(report, jf, indent=2)

    if args.junit_out:
        out_dir = os.path.dirname(os.path.abspath(args.junit_out))
        os.makedirs(out_dir, exist_ok=True)
        tree = build_junit_xml(report)
        if hasattr(ET, "indent"):
            ET.indent(tree, space="  ")
        tree.write(args.junit_out, encoding="utf-8", xml_declaration=True)

    print(
        f"[HEADLESS CI] Agents={','.join(slugs)} | Mode={args.mode} | "
        f"Total={totals['total']} Pass={totals['passed']} Fail={totals['failed']} Blocked={totals['blocked']}"
    )
    if "diff" in report:
        d = report["diff"]
        print(
            f"[BASELINE DIFF] NewFailures={len(d['new_failures'])} Fixed={len(d['fixed_tests'])} "
            f"NewBlocked={len(d['new_blocked'])} Unchanged={d['unchanged_count']}"
        )

    if totals["failed"] > 0:
        return 1
    if args.fail_on_blocked and totals["blocked"] > 0 and totals["passed"] == 0:
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())

