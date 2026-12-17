"""Real SQLite-backed Continuous Learning Engine and FastAPI routes for all IP agents."""
import hashlib
import logging
import re
import time
from collections import defaultdict
from typing import Any, Dict, List, Optional

import aiosqlite
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

logger = logging.getLogger("shared.learning_engine")


class PromoteRuleRequest(BaseModel):
    suggestion_id: Optional[str] = None
    name: Optional[str] = None
    pattern: Optional[str] = None
    description: Optional[str] = None
    confidence: Optional[float] = 0.9


class RealLearningLoop:
    """Mines real SQLite past_results for recurring failures, blocks, and RTT regressions,
    and promotes verified heuristic rules into the persistent SQLite rules table.
    """

    def __init__(self, db: Any, llm: Any = None, ip_name: str = "IP"):
        self.db = db
        self.llm = llm
        self.ip_name = ip_name.upper()
        self._cached_suggestions: Dict[str, Dict[str, Any]] = {}

    async def _ensure_db(self):
        if hasattr(self.db, "_ensure_initialized"):
            await self.db._ensure_initialized()
        elif hasattr(self.db, "init_db"):
            await self.db.init_db()

    async def get_active_rules(self) -> List[Dict[str, Any]]:
        """Read all promoted rules currently persisted in SQLite."""
        await self._ensure_db()
        async with aiosqlite.connect(self.db.db_path) as conn:
            conn.row_factory = aiosqlite.Row
            async with conn.execute(
                "SELECT id, name, pattern, description, confidence, timestamp FROM rules ORDER BY timestamp DESC"
            ) as cursor:
                rows = await cursor.fetchall()
                return [dict(r) for r in rows]

    async def save_rule(
        self,
        rule_id: str,
        name: str,
        pattern: str,
        description: str,
        confidence: float = 0.9,
    ) -> Dict[str, Any]:
        """Persist a heuristic rule into SQLite rules table."""
        await self._ensure_db()
        ts = time.time()
        async with aiosqlite.connect(self.db.db_path) as conn:
            await conn.execute(
                """
                INSERT OR REPLACE INTO rules (id, name, pattern, description, confidence, timestamp)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (rule_id, name, pattern, description, float(confidence), ts),
            )
            await conn.commit()
        return {
            "id": rule_id,
            "name": name,
            "pattern": pattern,
            "description": description,
            "confidence": float(confidence),
            "timestamp": ts,
        }

    async def delete_rule(self, rule_id: str) -> bool:
        """Delete a promoted rule by ID."""
        await self._ensure_db()
        async with aiosqlite.connect(self.db.db_path) as conn:
            cur = await conn.execute("DELETE FROM rules WHERE id = ?", (rule_id,))
            await conn.commit()
            return cur.rowcount > 0

    async def record_test_run(self, exec_res: Dict[str, Any], mcu_profile: str = "Detected Target"):
        """Persist single-test executor results (used by HDMI/eDP/TFT agents)."""
        if not exec_res:
            return
        await self._ensure_db()
        run_id = f"RUN-{self.ip_name}-{int(time.time())}"
        raw_log = exec_res.get("raw_log") or exec_res.get("response_received") or exec_res.get("error") or ""
        status = exec_res.get("status") or ("FAIL" if exec_res.get("error") or exec_res.get("error_msg") else "PASS")
        normalized = [{
            "test_id": exec_res.get("test_id", f"TC-{self.ip_name}-001"),
            "status": status,
            "rtt_ms": exec_res.get("rtt_ms", 0),
            "raw_log": str(raw_log),
            "anomalies": exec_res.get("anomalies", []),
        }]
        await self.db.save_results(normalized, run_id, mcu_profile)

    @staticmethod
    def _extract_failure_signature(raw_log: str) -> str:
        log = str(raw_log or "").strip()
        if "[BLOCKED_NO_HARDWARE]" in log or "STATUS=BLOCKED" in log:
            return "BLOCKED_NO_HARDWARE"
        if "[TIMEOUT]" in log or "timeout" in log.lower():
            return "HARDWARE_TIMEOUT"
        if "CRC16 mismatch" in log:
            return "CRC16_MISMATCH"
        if "framing error" in log.lower():
            return "FRAMING_ERROR"
        if "parity error" in log.lower():
            return "PARITY_ERROR"
        m = re.search(r"([A-Z0-9_]+(?:ERROR|FAIL|FAULT|ERR))", log)
        if m:
            return m.group(1)
        return (log[:48] if log else "EMPTY_TELEMETRY")

    async def generate_suggestions(self) -> Dict[str, Any]:
        """Cluster real SQLite failures and latency anomalies into promotable heuristic rules."""
        await self._ensure_db()
        recent_results = await self.db.get_recent_results(limit=250)
        active_rules = await self.get_active_rules()
        promoted_ids = {r["id"] for r in active_rules}
        promoted_patterns = {r["pattern"] for r in active_rules}
        stats = await self.db.get_stats()

        if not recent_results:
            return {
                "suggestions": [],
                "promoted_rules": active_rules,
                "stats": stats,
                "analyzed_runs": 0,
                "message": "No recorded test runs in database yet. Run a validation suite first.",
            }

        fail_clusters: Dict[str, List[dict]] = defaultdict(list)
        rtts_pass: List[float] = []
        test_totals: Dict[str, int] = defaultdict(int)
        test_fails: Dict[str, int] = defaultdict(int)

        for row in recent_results:
            tid = str(row.get("test_id") or "UNKNOWN")
            test_totals[tid] += 1
            st = str(row.get("status") or "").upper()
            rtt = float(row.get("rtt_ms") or 0.0)
            if st == "PASS" and rtt > 0:
                rtts_pass.append(rtt)
            elif st in ("FAIL", "BLOCKED"):
                test_fails[tid] += 1
                sig = self._extract_failure_signature(row.get("raw_log", ""))
                fail_clusters[f"{tid}::{sig}"].append(row)

        suggestions: List[Dict[str, Any]] = []

        # 1. Cluster real FAIL / BLOCKED recurring signatures
        ranked_clusters = sorted(fail_clusters.items(), key=lambda kv: len(kv[1]), reverse=True)
        for key, items in ranked_clusters[:6]:
            tid, sig = key.split("::", 1)
            count = len(items)
            total_for_tid = max(1, test_totals[tid])
            fail_rate = round((count / total_for_tid) * 100.0, 1)
            avg_rtt = round(sum(float(x.get("rtt_ms") or 0.0) for x in items) / count, 2)
            sample_log = str(items[0].get("raw_log") or "")[:160].strip()

            sug_id = "RULE-" + hashlib.sha1(f"{self.ip_name}:{tid}:{sig}".encode()).hexdigest()[:8].upper()
            if sig == "HARDWARE_TIMEOUT":
                rule_name = f"{tid} Timeout & Latency Guard"
                pattern = rf"(STATUS=PASS|{re.escape(tid)}|OK)"
                description = (
                    f"{tid} timed out {count}/{total_for_tid} times ({fail_rate}%). "
                    f"Recommended firmware baud/timeout check and explicit timeout ceiling guard."
                )
            elif sig == "BLOCKED_NO_HARDWARE":
                rule_name = f"{self.ip_name} Pre-Run Hardware Connectivity Gate"
                pattern = r"STATUS=PASS"
                description = (
                    f"{count} recent runs of {tid} were blocked due to missing physical USB-UART/SWD target bridge. "
                    f"Enforce physical link presence check before scheduled CI runs."
                )
            else:
                rule_name = f"{tid} Telemetry Regression Watch ({sig})"
                pattern = rf"(?!.*{re.escape(sig)}).*STATUS=PASS"
                description = (
                    f"Detected {count} real occurrences ({fail_rate}%) of '{sig}' in {tid}. "
                    f"Avg RTT={avg_rtt}ms. Sample: {sample_log}"
                )

            if sug_id in promoted_ids or pattern in promoted_patterns and sig not in ("HARDWARE_TIMEOUT",):
                continue

            conf = round(min(0.99, 0.72 + min(count, 10) * 0.025), 2)
            sug_obj = {
                "id": sug_id,
                "type": "failure_cluster_rule",
                "target_test_id": tid,
                "signature": sig,
                "name": rule_name,
                "pattern": pattern,
                "description": description,
                "reasoning": description,
                "evidence_count": count,
                "total_observations": total_for_tid,
                "failure_rate_pct": fail_rate,
                "avg_rtt_ms": avg_rtt,
                "sample_log": sample_log,
                "confidence": conf,
                "status": "pending",
            }
            suggestions.append(sug_obj)
            self._cached_suggestions[sug_id] = sug_obj

        # 2. Statistical RTT outlier detection across PASS runs
        if len(rtts_pass) >= 5:
            sorted_rtt = sorted(rtts_pass)
            avg_pass_rtt = sum(sorted_rtt) / len(sorted_rtt)
            p95_idx = min(len(sorted_rtt) - 1, int(len(sorted_rtt) * 0.95))
            p95_rtt = sorted_rtt[p95_idx]
            ceiling_ms = round(max(p95_rtt * 1.5, avg_pass_rtt * 2.0, 25.0), 1)
            rtt_rule_id = f"RULE-{self.ip_name}-RTT95"
            rtt_pattern = f"MAX_RTT_MS:{ceiling_ms}"
            if rtt_rule_id not in promoted_ids and rtt_pattern not in promoted_patterns:
                rtt_sug = {
                    "id": rtt_rule_id,
                    "type": "latency_sla_rule",
                    "target_test_id": "ALL",
                    "signature": "RTT_SLA_THRESHOLD",
                    "name": f"{self.ip_name} P95 Latency Ceiling ({ceiling_ms}ms)",
                    "pattern": rtt_pattern,
                    "description": (
                        f"Derived from {len(sorted_rtt)} real PASS runs (avg={avg_pass_rtt:.2f}ms, P95={p95_rtt:.2f}ms). "
                        f"Promotes automated failure flagging if hardware RTT exceeds {ceiling_ms}ms."
                    ),
                    "reasoning": f"Observed P95 RTT is {p95_rtt:.2f}ms across {len(sorted_rtt)} real samples; flag regressions > {ceiling_ms}ms.",
                    "evidence_count": len(sorted_rtt),
                    "total_observations": len(sorted_rtt),
                    "failure_rate_pct": 0.0,
                    "avg_rtt_ms": round(avg_pass_rtt, 2),
                    "confidence": 0.91,
                    "status": "pending",
                }
                suggestions.append(rtt_sug)
                self._cached_suggestions[rtt_rule_id] = rtt_sug

        return {
            "suggestions": suggestions,
            "promoted_rules": active_rules,
            "stats": stats,
            "analyzed_runs": len(recent_results),
            "message": f"Analyzed {len(recent_results)} persisted DB run(s); generated {len(suggestions)} heuristic suggestion(s).",
        }

    async def promote_suggestion(self, suggestion_id: str, override: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Persist a suggested or custom heuristic rule into SQLite rules table."""
        await self._ensure_db()
        if suggestion_id not in self._cached_suggestions:
            await self.generate_suggestions()

        sug = self._cached_suggestions.get(suggestion_id, {})
        ovr = override or {}
        rule_id = suggestion_id or f"RULE-{self.ip_name}-{int(time.time())}"
        name = ovr.get("name") or sug.get("name") or f"{self.ip_name} Learned Rule {rule_id}"
        pattern = ovr.get("pattern") or sug.get("pattern")
        description = ovr.get("description") or sug.get("description") or "Promoted from hardware failure telemetry"
        confidence = float(ovr.get("confidence") or sug.get("confidence") or 0.9)

        if not pattern:
            raise ValueError(f"Suggestion '{suggestion_id}' not found in pending telemetry clusters and no pattern provided.")

        saved = await self.save_rule(
            rule_id=rule_id,
            name=name,
            pattern=pattern,
            description=description,
            confidence=confidence,
        )
        stats = await self.db.get_stats()
        return {
            "status": "success",
            "rule": saved,
            "stats": stats,
            "message": f"Promoted '{name}' to persistent SQLite rule library ({stats.get('rules', 0)} active rules).",
        }


def attach_learning_routes(
    app: Any,
    slug: str,
    learning_loop: RealLearningLoop,
    kb_db: Any,
    get_telemetry_fn: Any = None,
):
    """Mount persistent continuous-learning, KB rule, and live telemetry sample endpoints."""
    router = APIRouter()
    prefix = f"/api/{slug.lower()}"

    @router.get(f"{prefix}/learning/suggestions")
    async def get_learning_suggestions():
        return await learning_loop.generate_suggestions()

    @router.post(f"{prefix}/learning/promote")
    async def promote_learning_suggestion(req: PromoteRuleRequest):
        try:
            override = {
                k: v
                for k, v in {
                    "name": req.name,
                    "pattern": req.pattern,
                    "description": req.description,
                    "confidence": req.confidence,
                }.items()
                if v is not None
            }
            return await learning_loop.promote_suggestion(req.suggestion_id or "", override=override)
        except ValueError as e:
            raise HTTPException(status_code=404, detail=str(e))

    @router.get(f"{prefix}/learning/rules")
    async def list_learning_rules():
        rules = await learning_loop.get_active_rules()
        stats = await kb_db.get_stats()
        return {"rules": rules, "total": len(rules), "stats": stats}

    @router.delete(f"{prefix}/learning/rules/{{rule_id}}")
    async def remove_learning_rule(rule_id: str):
        deleted = await learning_loop.delete_rule(rule_id)
        if not deleted:
            raise HTTPException(status_code=404, detail=f"Rule '{rule_id}' not found")
        stats = await kb_db.get_stats()
        return {"status": "deleted", "rule_id": rule_id, "stats": stats}

    @router.get(f"{prefix}/telemetry/samples")
    async def get_telemetry_samples():
        samples = get_telemetry_fn() if callable(get_telemetry_fn) else []
        return {"samples": list(samples), "total": len(samples)}

    @router.get(f"{prefix}/instances")
    async def get_ip_instances(mcu: str = "STM32F103xE"):
        try:
            from .agent_helpers import get_protocol_instances
        except ImportError:
            from agent_helpers import get_protocol_instances  # type: ignore

        instances = get_protocol_instances(slug, mcu)
        return {"protocol": slug.upper(), "mcu": mcu, "instances": instances}

    app.include_router(router)
