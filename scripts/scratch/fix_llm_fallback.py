import glob
import re

for f in glob.glob("*-ai-agent/backend/main.py"):
    with open(f, "r", encoding="utf-8") as fh:
        content = fh.read()
    
    # Update _call_skill logic to check for "error" in res and disable llm_svc.available
    old_call_skill = """    async def _call_skill(self, skill_func, fallback_func, *args, **kwargs):
        \"\"\"Call LLM with fallback to RuleEngine.\"\"\"
        if self.should_stop:
            raise InterruptedError()
            
        if llm_svc.available:
            try:
                return await asyncio.wait_for(skill_func(*args, **kwargs), timeout=6.0)
            except Exception as e:
                logger.warning(f"LLM call timed out or failed ({e}). Falling back to RuleEngine.")
                return fallback_func(*args, **kwargs)
        else:
            return fallback_func(*args, **kwargs)"""

    new_call_skill = """    async def _call_skill(self, skill_func, fallback_func, *args, **kwargs):
        \"\"\"Call LLM with fallback to RuleEngine.\"\"\"
        if self.should_stop:
            raise InterruptedError()
            
        if llm_svc.available:
            try:
                res = await asyncio.wait_for(skill_func(*args, **kwargs), timeout=2.0)
                if isinstance(res, dict) and ("error" in res or not res):
                    logger.warning(f"LLM returned error. Disabling LLM and falling back to RuleEngine.")
                    llm_svc.available = False
                    return fallback_func(*args, **kwargs)
                return res
            except Exception as e:
                logger.warning(f"LLM call timed out or failed ({e}). Falling back to RuleEngine.")
                llm_svc.available = False
                return fallback_func(*args, **kwargs)
        else:
            return fallback_func(*args, **kwargs)"""

    content = content.replace(old_call_skill, new_call_skill)
    
    with open(f, "w", encoding="utf-8") as fh:
        fh.write(content)
    print("Fixed _call_skill in:", f)

print("All agents updated with robust fallback!")
