import sys, os, asyncio
sys.path.insert(0, os.path.abspath("."))
from backend.test_generator_core import generate_spi_suite
from backend.shared.serial_executor_base import RealSerialExecutorBase

class SPIExec(RealSerialExecutorBase):
    ip_name = 'SPI'

async def main():
    from backend.shared.eval_utils import evaluate_hardware_output
    suite = generate_spi_suite()
    print(f"Total tests in SPI suite: {len(suite)}")
    ex = SPIExec()
    res = await ex.execute_suite(suite)
    evaluated = []
    for tc, r in zip(suite, res):
        ev = evaluate_hardware_output(
            test_id=tc.get('id', 'TC-SPI'),
            raw_log=r.get('raw_log', ''),
            expected_pattern=tc.get('expected_pattern', ''),
            timeout_ms=tc.get('timeout_ms', 500),
            execution_meta=r
        )
        evaluated.append(ev)
    passed = sum(1 for e in evaluated if e['status'] == 'PASS')
    failed = sum(1 for e in evaluated if e['status'] == 'FAIL')
    blocked = sum(1 for e in evaluated if e['status'] == 'BLOCKED')
    print(f"SPI Silicon Results: Total={len(evaluated)} Passed={passed} Failed={failed} Blocked={blocked} Pass Rate={(passed/len(evaluated))*100:.1f}%")
    if failed > 0:
        fails = [(tc, e, r) for tc, e, r in zip(suite, evaluated, res) if e['status'] == 'FAIL'][:10]
        for tc, e, r in fails:
            print("FAIL:", tc.get('id'), tc.get('command'), "Reason:", e.get('reasoning'), "Raw:", repr(r.get('raw_log'))[:80])

if __name__ == "__main__":
    asyncio.run(main())
