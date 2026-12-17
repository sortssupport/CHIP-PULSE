import glob
import re

pattern = re.compile(
    r"async def _call_skill\(self, skill_func, fallback_func, \*args, \*\*kwargs\):.*?"
    r"return fallback_func\(\*args, \*\*kwargs\)",
    re.DOTALL
)

replacement = """async def _call_skill(self, skill_func, fallback_func, *args, **kwargs):
        if self.should_stop:
            raise InterruptedError()
        if llm_svc.available:
            try:
                res = await asyncio.wait_for(skill_func(*args, **kwargs), timeout=2.0)
                if isinstance(res, dict) and ("error" in res or not res):
                    logger.warning("LLM returned error/empty. Falling back to RuleEngine.")
                    return fallback_func(*args, **kwargs)
                return res
            except Exception as e:
                logger.warning(f"LLM call timed out or failed ({e}). Falling back to RuleEngine.")
                return fallback_func(*args, **kwargs)
        else:
            return fallback_func(*args, **kwargs)"""

for f in glob.glob("*-ai-agent/backend/main.py"):
    with open(f, "r", encoding="utf-8") as fh:
        content = fh.read()
    
    new_content, count = pattern.subn(replacement, content)
    if count > 0:
        # Also ensure evaluation phase has fallback guard
        old_eval = 'eval_res = await self._call_skill(\n                    llm_svc.analyze_output, RuleEngine.analyze_output,\n                    tc_id, rr["raw_log"], tc.get("expected_response", "OK"), tc.get("timeout_ms", 1000)\n                )\n                rr.update(eval_res)'
        guarded_eval = old_eval + '\n                if not isinstance(eval_res, dict) or eval_res.get("status") not in ("PASS", "FAIL", "BLOCKED"):\n                    eval_res = RuleEngine.analyze_output(tc_id, rr.get("raw_log", ""), tc.get("expected_response", "OK"), tc.get("timeout_ms", 1000))\n                    rr.update(eval_res)'
        
        if old_eval in new_content and 'eval_res.get("status") not in ("PASS", "FAIL", "BLOCKED")' not in new_content:
            new_content = new_content.replace(old_eval, guarded_eval)

        with open(f, "w", encoding="utf-8") as fh:
            fh.write(new_content)
        print(f"Updated {f}")
    else:
        print(f"Pattern not found in {f}")

print("Done updating all agents!")
