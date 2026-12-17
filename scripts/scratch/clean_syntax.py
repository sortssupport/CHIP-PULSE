import glob
import re

clean_call_skill = """    async def _call_skill(self, skill_func, fallback_func, *args, **kwargs):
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
            return fallback_func(*args, **kwargs)

    async def run_full_pipeline(self):"""

pattern = re.compile(
    r"[ \t]*async def _call_skill\(self, skill_func, fallback_func, \*args, \*\*kwargs\):[\s\S]*?async def run_full_pipeline\(self\):"
)

for f in glob.glob("*-ai-agent/backend/main.py"):
    with open(f, "r", encoding="utf-8") as fh:
        content = fh.read()
    
    if "async def _call_skill" in content:
        new_content = pattern.sub(clean_call_skill, content)
        with open(f, "w", encoding="utf-8") as fh:
            fh.write(new_content)
        
        # Validate syntax
        try:
            compile(new_content, f, "exec")
            print(f"[OK] Syntax clean: {f}")
        except Exception as e:
            print(f"[ERR] Syntax error in {f}: {e}")

print("All main.py files verified and cleaned!")
