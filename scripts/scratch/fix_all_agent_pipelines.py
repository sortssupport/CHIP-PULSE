import re
import os

AGENTS = ["spi-ai-agent", "i2c-ai-agent", "can-ai-agent", "gpio-ai-agent"]
BASE_DIR = r"f:\office\main_project"

for agent in AGENTS:
    main_path = os.path.join(BASE_DIR, agent, "backend", "main.py")
    if not os.path.exists(main_path):
        continue
    
    with open(main_path, "r", encoding="utf-8") as f:
        content = f.read()

    # 1. Fix _call_skill to catch error dicts and fall back immediately
    old_call_skill = """    async def _call_skill(self, skill_func, fallback_func, *args, **kwargs):
        if self.should_stop:
            raise InterruptedError()
        if llm_svc.available:
            try:
                return await asyncio.wait_for(skill_func(*args, **kwargs), timeout=6.0)
            except Exception as e:
                logger.warning(f'LLM call timed out or failed ({e}). Falling back to RuleEngine.')
                return fallback_func(*args, **kwargs)
        else:
            return fallback_func(*args, **kwargs)"""

    new_call_skill = """    async def _call_skill(self, skill_func, fallback_func, *args, **kwargs):
        if self.should_stop:
            raise InterruptedError()
        if llm_svc.available:
            try:
                res = await asyncio.wait_for(skill_func(*args, **kwargs), timeout=2.0)
                if isinstance(res, dict) and ("error" in res or not res):
                    logger.warning("LLM returned error or empty response. Falling back to RuleEngine.")
                    return fallback_func(*args, **kwargs)
                return res
            except Exception as e:
                logger.warning(f"LLM call timed out or failed ({e}). Falling back to RuleEngine.")
                return fallback_func(*args, **kwargs)
        else:
            return fallback_func(*args, **kwargs)"""

    if old_call_skill in content:
        content = content.replace(old_call_skill, new_call_skill)
        print(f"[{agent}] Patched _call_skill")
    else:
        # Try regex replace if whitespace differed
        pattern = r"async def _call_skill\(self, skill_func, fallback_func, \*args, \*\*kwargs\):[\s\S]*?return fallback_func\(\*args, \*\*kwargs\)"
        content = re.sub(pattern, new_call_skill.strip(), content)
        print(f"[{agent}] Patched _call_skill via regex")

    # 2. Add fallback safeguard in output analysis
    target_eval = "eval_res = await self._call_skill("
    if target_eval in content and "if not isinstance(eval_res, dict) or eval_res.get(\"status\") not in" not in content:
        sub_pattern = r"(eval_res = await self\._call_skill\([\s\S]*?\)\s*rr\.update\(eval_res\))"
        replacement = r"""\1
                if not isinstance(eval_res, dict) or eval_res.get("status") not in ("PASS", "FAIL", "BLOCKED"):
                    eval_res = RuleEngine.analyze_output(tc_id, rr.get("raw_log", ""), tc.get("expected_response", "OK"), tc.get("timeout_ms", 1000))
                    rr.update(eval_res)"""
        content = re.sub(sub_pattern, replacement, content)
        print(f"[{agent}] Added eval_res status safeguard")

    with open(main_path, "w", encoding="utf-8") as f:
        f.write(content)

print("All peripheral agents patched successfully!")
