import os

main_path = r'backend/agents/uart-ai-agent/backend/main.py'
with open(main_path, 'r', encoding='utf-8') as f:
    content = f.read()

content_norm = content.replace('\r\n', '\n')

old_part = """            finally:
                try:
                    executor.disconnect()
                except Exception:
                    pass
    # Mark execution cards as done
                await self._emit("execution", "scheduler", "done", {
                    "total": total_tests,
                    "completed": completed_count,
                    "current_test": None,
                    "current_test_name": None,
                    "estimated_remaining_s": 0
                })
                await self._emit("execution", "executor", "done", {
                    "status": "complete",
                    "tests_executed": completed_count
                })"""

new_part = """            except Exception as exec_err:
                logger.error(f"Execution error encountered: {exec_err}")
            finally:
                try:
                    executor.disconnect()
                except Exception:
                    pass
                last_tc = test_cases[-1] if test_cases else {}
                last_res = raw_results[-1] if raw_results else {}
                # Mark execution cards as done
                await self._emit("execution", "scheduler", "done", {
                    "total": total_tests,
                    "completed": completed_count,
                    "current_test": None,
                    "current_test_name": None,
                    "estimated_remaining_s": 0
                })
                await self._emit("execution", "executor", "done", {
                    "status": "complete",
                    "tests_executed": completed_count,
                    "current_test": last_tc.get("id"),
                    "current_test_name": last_tc.get("name", "All tests completed"),
                    "stimulus_sent": last_tc.get("stimulus", ""),
                    "response_received": last_res.get("raw_log", "")[:200] or "Execution complete",
                    "rtt_ms": last_res.get("rtt_ms", 0)
                })"""

if old_part in content_norm:
    content_norm = content_norm.replace(old_part, new_part, 1)
    with open(main_path, 'w', encoding='utf-8', newline='\r\n') as f:
        f.write(content_norm.replace('\n', '\r\n'))
    print("SUCCESS: Updated uart main.py")
else:
    print("FAILED: old_part not found")

