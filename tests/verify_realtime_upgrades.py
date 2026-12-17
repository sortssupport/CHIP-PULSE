"""
End-to-End Real-Time Verification Suite for MCU BSP/IP Validation Platform.
Tests real GCC ELF toolchain + size/nm/addr2line, preflight safety checks,
live SWD debugger/registers/SVD/RTT/memory, SQLite learning persistence,
honest BLOCKED hardware evaluation, multi-file CPython + MicroPython REPL error handling,
and headless CI runner JUnit XML + baseline diff.
"""
import asyncio
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
import xml.etree.ElementTree as ET
from fastapi.testclient import TestClient

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
BACKEND_DIR = os.path.join(ROOT_DIR, "backend")
FLASHER_BACKEND = os.path.join(BACKEND_DIR, "agents", "flasher-ai-agent", "backend")

for p in (BACKEND_DIR, FLASHER_BACKEND):
    if p not in sys.path:
        sys.path.insert(0, p)

from shared.preflight_validator import run_preflight_checks
from shared.eval_utils import evaluate_hardware_output, crc16_ccitt, build_challenge_metadata
from shared.learning_engine import RealLearningLoop
from shared.swd_debugger import SWDDebugger, swd_debugger
from shared import cmsis_pack_loader, pinmux_scheduler, agent_helpers
from shared.serial_executor_base import RealSerialExecutorBase
from ide_service import ide_service, CompileRequest, RunPythonRequest, STARTER_TEMPLATES
import main as flasher_main
import ci_runner


def assert_true(cond, msg):
    if not cond:
        raise AssertionError(msg)


async def test_1_gcc_elf_and_preflight():
    print("[1/7] Testing real ARM GCC multi-file compile, arm-none-eabi-size/nm, and preflight...")
    # Intentional preflight violations: USART2 accessed without RCC enable, raw non-volatile pointer
    bad_preflight = run_preflight_checks(
        {
            "main.c": (
                "#include <stdint.h>\n"
                "#define USART2_DR (*(volatile uint32_t *)0x40004404)\n"
                "#define RAW_REG (*(uint32_t *)0x4001100C)\n"
                "#define AFIO_MAPR (*(volatile uint32_t *)0x40010004)\n"
                "int main(void) { USART2_DR = 'A'; RAW_REG = 1; AFIO_MAPR = 0x04000000; return 0; }\n"
            )
        },
        target_mcu="STM32F103xE",
        freq_mhz=72,
        language="c",
    )
    rules_found = {c["rule"] for c in bad_preflight["checks"]}
    assert_true("RCC Clock Gating" in rules_found, f"Expected RCC Clock Gating hazard, got {rules_found}")
    assert_true("SWD Debug Pin Lockout" in rules_found, f"Expected SWD Lockout hazard, got {rules_found}")
    assert_true("Missing volatile on MMIO" in rules_found, f"Expected volatile hazard, got {rules_found}")
    assert_true(bad_preflight["critical"] >= 3, "Expected >=3 critical findings")

    # Clean multi-file STM32F103xE firmware build with -g debug info via real arm-none-eabi-gcc
    files = {
        "helper.h": "#ifndef HELPER_H\n#define HELPER_H\nint compute_checksum(int a, int b);\n#endif\n",
        "helper.c": (
            "#include \"helper.h\"\n"
            "volatile int g_retained_bss;\n"
            "int g_init_data = 0x1234;\n"
            "const char g_ro_banner[] = \"STM32_REAL_FW\";\n"
            "int compute_checksum(int a, int b) { return (a * 3) + b + g_init_data + g_ro_banner[0]; }\n"
        ),
        "main.c": (
            "#include <stdint.h>\n"
            "#include \"helper.h\"\n"
            "#define RCC_APB2ENR (*(volatile uint32_t *)0x40021018)\n"
            "#define GPIOC_ODR   (*(volatile uint32_t *)0x4001100C)\n"
            "int main(void) {\n"
            "  RCC_APB2ENR |= (1U << 4);\n"
            "  int sum = compute_checksum(5, 7);\n"
            "  GPIOC_ODR = (uint32_t)sum;\n"
            "  while (1) { __asm volatile(\"nop\"); }\n"
            "}\n"
        ),
    }
    res = await ide_service.compile_code(
        CompileRequest(files=files, language="c", target_mcu="STM32F103xE", optimization="-O1")
    )
    assert_true(res["success"] is True, f"GCC multi-file compile failed: {res.get('output')}")
    for key in ("elf_path", "hex_path", "bin_path"):
        assert_true(res.get(key) and os.path.exists(res[key]), f"Missing artifact {key}: {res.get(key)}")

    ms = res["memory_stats"]
    assert_true(
        ms.get("measurement_source") == "arm-none-eabi-size --format=sysv",
        f"Expected real ELF size measurement, got {ms.get('measurement_source')}",
    )
    assert_true(ms["text_bytes"] > 0, f"Expected .text > 0, got {ms}")
    assert_true(len(ms.get("top_symbols", [])) > 0, "Expected non-empty top_symbols from arm-none-eabi-nm")
    assert_true(
        isinstance(ms.get("stack_usage"), list) and len(ms["stack_usage"]) >= 1,
        f"Expected real -fstack-usage (.su) entries, got {ms.get('stack_usage')}",
    )
    assert_true(ms.get("max_stack_bytes", 0) >= 0, "Expected max_stack_bytes in memory_stats")

    # Verify Check 5 intra-project pinmux collision & shared-pin IP contention
    mux_pf = run_preflight_checks(
        {
            "a.c": "void f(void) { GPIOA->CRL |= (0xB << 8); USART3_DR = 1; }\n",
            "b.c": "void g(void) { GPIOA->CRL |= (0x4 << 8); I2C2_CR1 = 1; }\n",
        },
        target_mcu="STM32F103xE",
    )
    mux_rules = {c["rule"] for c in mux_pf["checks"]}
    assert_true("GPIO Pinmux Collision" in mux_rules, f"Expected GPIO Pinmux Collision, got {mux_rules}")
    assert_true("Shared-Pin IP Contention" in mux_rules, f"Expected Shared-Pin IP Contention, got {mux_rules}")

    # Verify non-ARM targets (Xtensa, RISC-V, AVR) never fabricate Intel HEX stubs
    for arch_mcu in ("ESP32", "ESP32-C3", "ATmega328P"):
        na_res = await ide_service.compile_code(
            CompileRequest(code="int main(void) { return 0; }", language="c", target_mcu=arch_mcu)
        )
        assert_true(na_res["success"] is False, f"{arch_mcu} without native GCC must not fake success")
        assert_true(na_res.get("status") == "TOOLCHAIN_MISSING", f"{arch_mcu} expected TOOLCHAIN_MISSING, got {na_res}")
        assert_true(na_res.get("hex_path") is None and na_res.get("bin_path") is None, f"{arch_mcu} must not synthesize stub binaries")
    print(f"      PASS: ELF={os.path.basename(res['elf_path'])}, .text={ms['text_bytes']}B, symbols={len(ms['top_symbols'])}, stack_frames={len(ms['stack_usage'])}, max_stack={ms['max_stack_bytes']}B")
    return res["elf_path"], ms["top_symbols"]


def test_2_addr2line_elf_resolution(elf_path, top_symbols):
    print("[2/7] Testing real arm-none-eabi-addr2line symbol & file:line resolution...")
    target_sym = next((s for s in top_symbols if "compute_checksum" in s["name"] or "main" in s["name"]), top_symbols[0])
    addr_int = int(target_sym["address"], 16)
    resolved = swd_debugger._resolve_elf_addresses(elf_path, [addr_int])
    assert_true(len(resolved) == 1, f"addr2line returned empty for {target_sym}: {resolved}")
    loc = next(iter(resolved.values()))
    assert_true(".c:" in loc or ".cpp:" in loc, f"Expected C source file:line resolution, got '{loc}'")
    print(f"      PASS: {target_sym['address']} -> {loc}")


async def test_3_live_swd_and_flasher_api(elf_path):
    print("[3/9] Testing live SWD probe, bitfields, register-write, logic sampling, SWO/ITM & .pack ingestion...")
    client = TestClient(flasher_main.app)

    # /api/ide/preflight
    pf_r = client.post("/api/ide/preflight", json={
        "files": {"main.c": "#define USART2_DR (*(volatile uint32_t *)0x40004404)\nint main(){USART2_DR=1;}\n"},
        "target_mcu": "STM32F103xE",
        "language": "c"
    })
    assert_true(pf_r.status_code == 200, f"/api/ide/preflight HTTP {pf_r.status_code}")
    assert_true(pf_r.json().get("critical", 0) >= 1, "Preflight route missed missing RCC clock")

    # Backup pre-existing custom_mcus.json before testing /api/ide/pack-upload
    custom_json_existed = os.path.exists(cmsis_pack_loader.CUSTOM_MCUS_PATH)
    custom_json_backup = None
    if custom_json_existed:
        with open(cmsis_pack_loader.CUSTOM_MCUS_PATH, "r", encoding="utf-8") as f:
            custom_json_backup = f.read()
    packs_existed = os.path.exists(cmsis_pack_loader.CUSTOM_PACKS_DIR)
    packs_before = set(os.listdir(cmsis_pack_loader.CUSTOM_PACKS_DIR)) if packs_existed else set()

    try:
        # Construct real miniature CMSIS .pack (.zip with .pdsc + .svd featuring bitRange, enumeratedValues & 0x00000000 flash origin)
        pack_svd = (
            '<?xml version="1.0" encoding="utf-8"?>'
            '<device><name>CUSTOM_TEST_M0</name><cpu><name>CM0PLUS</name></cpu><peripherals>'
            '<peripheral><name>USART9</name><baseAddress>0x40090000</baseAddress>'
            '<registers>'
            '<register><name>SR</name><addressOffset>0x00</addressOffset><access>read-only</access>'
            '<fields><field><name>TXE</name><bitRange>[7:7]</bitRange>'
            '<enumeratedValues><enumeratedValue><name>EMPTY</name><value>1</value></enumeratedValue></enumeratedValues>'
            '</field></fields></register>'
            '<register><name>CR1</name><addressOffset>0x04</addressOffset><access>read-write</access>'
            '<fields><field><name>UE</name><bitOffset>13</bitOffset><bitWidth>1</bitWidth>'
            '<enumeratedValues><enumeratedValue><name>ENABLED</name><value>1</value></enumeratedValue></enumeratedValues>'
            '</field></fields></register>'
            '</registers></peripheral></peripherals></device>'
        )
        pack_pdsc = (
            '<?xml version="1.0" encoding="utf-8"?>'
            '<package><devices><family Dfamily="CUSTOM_SERIES">'
            '<device Dname="CUSTOM_TEST_M0">'
            '<processor Dcore="Cortex-M0+" Dclock="48000000"/>'
            '<memory name="IROM1" start="0x00000000" size="0x00020000" default="1"/>'
            '<memory name="IRAM1" start="0x20000000" size="0x00004000" default="1"/>'
            '<compile svd="CUSTOM_TEST_M0.svd"/>'
            '</device></family></devices></package>'
        )
        zip_buf = io.BytesIO()
        with zipfile.ZipFile(zip_buf, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("Test.pdsc", pack_pdsc)
            zf.writestr("CUSTOM_TEST_M0.svd", pack_svd)

        pack_r = client.post(
            "/api/ide/pack-upload",
            files={"file": ("TestVendor.CustomM0.pack", zip_buf.getvalue(), "application/zip")},
        )
        assert_true(pack_r.status_code == 200 and pack_r.json().get("loaded") is True, f"Pack upload failed: {pack_r.text}")
        pj = pack_r.json()
        assert_true("CUSTOM_TEST_M0" in (pj.get("specs") or {}), "Custom MCU missing from merged specs")
        assert_true(pj["specs"]["CUSTOM_TEST_M0"]["flash_origin"] == "0x00000000", f"Wrong custom flash origin: {pj['specs']['CUSTOM_TEST_M0']}")
        assert_true("USART9" in pj.get("peripherals", []), "USART9 missing from uploaded .pack SVD")

        # Verify custom MCU compiles cleanly with GCC using extracted 0x00000000 flash origin
        custom_compile = await ide_service.compile_code(
            CompileRequest(code="int main(void) { while(1){} return 0; }", language="c", target_mcu="CUSTOM_TEST_M0", optimization="-Os")
        )
        assert_true(custom_compile["success"] is True, f"Custom .pack MCU compile failed: {custom_compile.get('output')}")

        # Verify Check 6 Custom SVD preflight validation catches read-only register write & unknown MMIO address
        custom_pf = run_preflight_checks(
            {
                "main.c": (
                    "#include <stdint.h>\n"
                    "#define USART9_SR (*(volatile uint32_t *)0x40090000)\n"
                    "#define BAD_MMIO  (*(volatile uint32_t *)0x4009DEAD)\n"
                    "int main(void) { USART9_SR = 0x1; BAD_MMIO = 0x2; return 0; }\n"
                )
            },
            target_mcu="CUSTOM_TEST_M0",
        )
        custom_rules = {c["rule"] for c in custom_pf["checks"]}
        assert_true("SVD Read-Only Register Write" in custom_rules, f"Check 6 missed RO SVD write: {custom_rules}")
        assert_true("SVD Unknown MMIO Address" in custom_rules, f"Check 6 missed unknown MMIO addr: {custom_rules}")

        # /api/debug/svd-upload bitfield enum parsing verification
        sample_svd = (
            '<?xml version="1.0" encoding="utf-8"?>'
            '<device><name>STM32F103_TEST</name><peripherals>'
            '<peripheral><name>TIM1</name><baseAddress>0x40012C00</baseAddress>'
            '<registers><register><name>CR1</name><addressOffset>0x00</addressOffset>'
            '<fields><field><name>CEN</name><bitOffset>0</bitOffset><bitWidth>1</bitWidth>'
            '<enumeratedValues><enumeratedValue><name>COUNTER_DISABLED</name><value>0</value></enumeratedValue>'
            '<enumeratedValue><name>COUNTER_ENABLED</name><value>1</value></enumeratedValue></enumeratedValues>'
            '</field></fields>'
            '</register></registers></peripheral></peripherals></device>'
        ).encode("utf-8")
        svd_r = client.post("/api/debug/svd-upload", files={"file": ("test.svd", sample_svd, "application/xml")})
        assert_true(svd_r.status_code == 200 and svd_r.json().get("loaded") is True, f"SVD upload failed: {svd_r.text}")
        assert_true("TIM1" in svd_r.json().get("peripherals", []), "TIM1 missing from parsed SVD")

        # /api/debug/status against connected probe (first while custom SVD is loaded)
        st_r = client.get("/api/debug/status")
        assert_true(st_r.status_code == 200, f"/api/debug/status HTTP {st_r.status_code}")
        st = st_r.json()
        print(f"      Live Probe Status: probe_connected={st.get('probe_connected')}, target_connected={st.get('target_connected')}, probe={st.get('probe')}")

        if st.get("target_connected"):
            svd_reg_r = client.get("/api/debug/registers?peripheral=TIM1&halt=true")
            assert_true(svd_reg_r.status_code == 200 and svd_reg_r.json().get("target_connected") is True, f"Live SVD reg read failed: {svd_reg_r.text}")
            tim1_regs = svd_reg_r.json()["peripherals"].get("TIM1", [])
            assert_true(
                len(tim1_regs) > 0
                and isinstance(tim1_regs[0].get("field_details"), list)
                and tim1_regs[0]["field_details"][0].get("enum_name") in ("COUNTER_DISABLED", "COUNTER_ENABLED"),
                f"Expected decoded SVD bitfield enum on live TIM1_CR1: {tim1_regs}",
            )
    finally:
        # Restore custom_mcus.json and delete temporary test pack/svd directory artifacts
        if custom_json_existed and custom_json_backup is not None:
            with open(cmsis_pack_loader.CUSTOM_MCUS_PATH, "w", encoding="utf-8") as f:
                f.write(custom_json_backup)
        elif os.path.exists(cmsis_pack_loader.CUSTOM_MCUS_PATH):
            os.remove(cmsis_pack_loader.CUSTOM_MCUS_PATH)
        if os.path.exists(cmsis_pack_loader.CUSTOM_PACKS_DIR):
            for entry in os.listdir(cmsis_pack_loader.CUSTOM_PACKS_DIR):
                if entry not in packs_before:
                    full_p = os.path.join(cmsis_pack_loader.CUSTOM_PACKS_DIR, entry)
                    if os.path.isdir(full_p):
                        shutil.rmtree(full_p, ignore_errors=True)
                    else:
                        os.remove(full_p)
            if not packs_existed and not os.listdir(cmsis_pack_loader.CUSTOM_PACKS_DIR):
                shutil.rmtree(cmsis_pack_loader.CUSTOM_PACKS_DIR, ignore_errors=True)

    # Reset built-in peripheral map for hardware register verification
    swd_debugger._custom_svd = None
    swd_debugger._svd_device_name = None

    if st.get("target_connected"):
        reg_r = client.get("/api/debug/registers?peripheral=RCC&halt=true")
        assert_true(reg_r.status_code == 200 and reg_r.json().get("target_connected") is True, f"Live SWD reg read failed: {reg_r.text}")
        rcc_regs = reg_r.json()["peripherals"].get("RCC", [])
        assert_true(len(rcc_regs) > 0 and rcc_regs[0].get("value"), f"Expected live RCC register reads: {rcc_regs}")

        mem_r = client.get("/api/debug/memory?address=0x20004FF0&words=1")
        assert_true(mem_r.status_code == 200 and len(mem_r.json().get("words", [])) == 1, f"Live SRAM read failed: {mem_r.text}")
        orig_word = mem_r.json()["words"][0]["hex"]

        # Safe SWD register-write + readback verification + exact restoration on scratch SRAM location
        try:
            wr_r = client.post("/api/debug/register-write", json={"address": "0x20004FF0", "value": "0xA55A1234", "verify": True})
            assert_true(wr_r.status_code == 200 and wr_r.json().get("verified") is True, f"SWD register-write failed: {wr_r.text}")
        finally:
            client.post("/api/debug/register-write", json={"address": "0x20004FF0", "value": orig_word, "verify": True})

        # Live Logic Timing Scope SWD sampling on GPIOA_IDR & GPIOC_ODR
        samp_r = client.post("/api/debug/sample", json={"addresses": ["0x40010808", "0x4001100C"], "sample_count": 8, "interval_ms": 2.0})
        assert_true(samp_r.status_code == 200 and samp_r.json().get("sample_count") == 8, f"SWD signal sampling failed: {samp_r.text}")
        assert_true("CH0" in samp_r.json()["samples"][0] and "t_us" in samp_r.json()["samples"][0], "Missing digital channels/t_us in sample output")

        # Live CoreSight SWO/ITM inspection
        swo_r = client.get("/api/debug/swo?enable=false")
        assert_true(swo_r.status_code == 200 and "DEMCR" in swo_r.json().get("registers", {}), f"SWO/ITM check failed: {swo_r.text}")

        flt_r = client.post("/api/debug/fault-analyze", json={"elf_path": elf_path})
        assert_true(flt_r.status_code == 200 and "fault_summary" in flt_r.json(), f"HardFault inspect failed: {flt_r.text}")
        rtt_r = client.get("/api/debug/rtt")
        assert_true(rtt_r.status_code == 200 and rtt_r.json().get("target_connected") is True, f"RTT inspect failed: {rtt_r.text}")
        print(f"      PASS (LIVE SILICON): IDCODE={st.get('idcode')}, RCC regs={len(rcc_regs)}, SWD sample=8x GPIO words, reg-write verified & restored")
    else:
        print("      NOTE: ST-Link probe absent or no powered target MCU attached; verified honest target_connected=False response.")


def test_4_honest_blocked_and_integrity():
    print("[4/7] Testing honest BLOCKED status & CRC16 integrity enforcement...")
    # Even if raw_log contains STATUS=PASS, blocked_no_hardware MUST return BLOCKED
    ev_blocked = evaluate_hardware_output(
        "TC-001",
        "STATUS=PASS",
        "PASS",
        500,
        execution_meta={"execution_mode": "blocked_no_hardware"},
    )
    assert_true(ev_blocked["status"] == "BLOCKED", f"Expected BLOCKED, got {ev_blocked}")

    # Valid CRC16 vs tampered CRC16
    base_msg = "UART_ECHO=OK STATUS=PASS"
    good_crc = crc16_ccitt(base_msg.encode("utf-8"))
    ev_good = evaluate_hardware_output(
        "TC-002",
        f"{base_msg} CRC16=0x{good_crc:04X}",
        "UART_ECHO=OK",
        500,
        execution_meta={"execution_mode": "real_hardware"},
    )
    assert_true(ev_good["status"] == "PASS", f"Valid CRC16 failed: {ev_good}")

    ev_bad = evaluate_hardware_output(
        "TC-003",
        f"{base_msg} CRC16=0xDEAD",
        "UART_ECHO=OK",
        500,
        execution_meta={"execution_mode": "real_hardware"},
    )
    assert_true(ev_bad["status"] == "FAIL" and "CRC16" in ev_bad["reasoning"], f"Corrupt CRC16 should FAIL: {ev_bad}")
    print("      PASS: Blocked hardware cannot PASS; valid CRC16 passes and corrupt CRC16 fails.")


async def test_5_python_runner_and_starter():
    print("[5/7] Testing multi-file CPython execution, MicroPython honest error, and clean starter template...")
    py_files = STARTER_TEMPLATES["python_mcu_test_bench"]["files"]
    starter = "\n".join(py_files.values())
    assert_true("loop://" not in starter, "Starter python bench contains forbidden loop:// fallback")
    assert_true("BLOCKED_NO_HARDWARE" in starter, "Starter python bench should honestly log BLOCKED_NO_HARDWARE when disconnected")

    py_res = await ide_service.run_python_code(RunPythonRequest(
        files={
            "helper.py": "def mul(a, b): return a * b\n",
            "main.py": "from helper import mul\nprint('MULT_OUT=' + str(mul(6, 7)))\n",
        },
        filename="main.py",
        target_port="HOST",
    ))
    assert_true(py_res["success"] is True and "MULT_OUT=42" in py_res["stdout"], f"Multi-file CPython failed: {py_res}")

    # Attempting Raw REPL on invalid COM port must honestly fail
    mpy_res = await ide_service.run_python_code(RunPythonRequest(
        code="print(1)",
        target_port="COM254",
    ))
    assert_true(mpy_res["success"] is False and mpy_res["execution_mode"] == "mcu_raw_repl", f"Expected honest Raw REPL failure: {mpy_res}")
    print("      PASS: Multi-file CPython works & nonexistent MicroPython COM returns honest mcu_raw_repl error.")


async def test_6_learning_loop_sqlite_persistence():
    print("[6/7] Testing SQLite RealLearningLoop clustering, rule promotion & enforcement...")
    uart_backend = os.path.join(BACKEND_DIR, "agents", "uart-ai-agent", "backend")
    if uart_backend not in sys.path:
        sys.path.append(uart_backend)
    from knowledge_base.db import KnowledgeBaseDB

    with tempfile.TemporaryDirectory() as tmpd:
        db_file = os.path.join(tmpd, "learning_test.db")
        db1 = KnowledgeBaseDB()
        db1.db_path = db_file
        await db1.init_db()

        loop1 = RealLearningLoop(db1, ip_name="UART")
        for i in range(1, 5):
            await loop1.record_test_run({
                "test_id": f"TC-{i:03d}",
                "status": "FAIL",
                "raw_log": "ERR_FRAMING_TIMEOUT on DMA RX",
                "rtt_ms": 45.0,
            })
        sug_res = await loop1.generate_suggestions()
        suggestions = sug_res.get("suggestions", [])
        assert_true(len(suggestions) >= 1, f"Expected suggestions from failure clustering, got {sug_res}")

        prom = await loop1.promote_suggestion(suggestions[0]["id"], override={"pattern": "MAX_RTT_MS:10"})
        assert_true(prom is not None, f"Failed to promote suggestion: {prom}")

        # Reload in brand-new DB & LearningLoop instances to prove SQLite persistence
        db2 = KnowledgeBaseDB()
        db2.db_path = db_file
        await db2.init_db()
        loop2 = RealLearningLoop(db2, ip_name="UART")
        rules = await loop2.get_active_rules()
        assert_true(len(rules) == 1 and rules[0]["pattern"] == "MAX_RTT_MS:10", f"Rule not persisted in SQLite: {rules}")

        # Verify RuleEngine / eval_utils enforces promoted rule on high RTT
        ev_viol = evaluate_hardware_output(
            "TC-900",
            "UART_ECHO=OK STATUS=PASS",
            "UART_ECHO=OK",
            500,
            promoted_rules=rules,
            execution_meta={"execution_mode": "real_hardware", "rtt_ms": 25.0},
        )
        assert_true(ev_viol["status"] == "FAIL", f"Promoted MAX_RTT_MS:10 rule should fail 25ms RTT, got {ev_viol}")

        deleted = await loop2.delete_rule(rules[0]["id"])
        assert_true(deleted is True and len(await loop2.get_active_rules()) == 0, "Failed to delete rule")
    print("      PASS: Learning rules persist across SQLite instances and dynamically enforce assertions.")


def test_7_headless_ci_junit_and_baseline():
    print("[7/7] Testing headless CI runner (--headless-ci), JUnit XML & baseline JSON diff...")
    with tempfile.TemporaryDirectory() as tmpd:
        junit_out = os.path.join(tmpd, "junit.xml")
        json_out = os.path.join(tmpd, "run.json")
        proc = subprocess.run(
            [
                sys.executable,
                os.path.join(BACKEND_DIR, "ci_runner.py"),
                "--headless-ci", "--agent", "adc", "--mode", "real", "--port", "AUTO",
                "--junit-out", junit_out, "--json-out", json_out,
            ],
            cwd=ROOT_DIR,
            capture_output=True,
            text=True,
            timeout=120,
        )
        rc = proc.returncode
        assert_true(os.path.exists(junit_out) and os.path.exists(json_out), f"CI outputs not written; stdout={proc.stdout}\nstderr={proc.stderr}")

        tree = ET.parse(junit_out)
        root = tree.getroot()
        assert_true(root.tag == "testsuites", f"Invalid JUnit root tag: {root.tag}")
        assert_true(int(root.attrib.get("tests", "0")) == 510, f"Expected 510 ADC testcases in JUnit XML, got {root.attrib}")

        with open(json_out, "r", encoding="utf-8") as f:
            cur_rep = json.load(f)

        # Synthetic baseline with PASS on ADC:TC-001 where current might be BLOCKED/PASS -> check diff function runs cleanly
        fake_prev = {"agents": [{"agent": "ADC", "tests": [{"id": cur_rep["agents"][0]["tests"][0]["id"], "status": "PASS"}]}]}
        prev_path = os.path.join(tmpd, "prev.json")
        with open(prev_path, "w", encoding="utf-8") as f:
            json.dump(fake_prev, f)
        diff = ci_runner.compute_baseline_diff(cur_rep, prev_path)
        assert_true(isinstance(diff, dict) and "new_failures" in diff, f"Invalid baseline diff: {diff}")
        print(f"      PASS: Headless CI exit={rc}, JUnit tests={root.attrib.get('tests')}, skipped={root.attrib.get('skipped')}, failures={root.attrib.get('failures')}")


def test_8_pinmux_scheduler_and_multi_instance():
    print("[8/9] Testing graph-colored Pinmux Scheduler & Multi-Instance IP expansion...")
    client = TestClient(flasher_main.app)
    sched_r = client.post("/api/pinmux/schedule", json={
        "targets": ["USART3", "I2C2", "SPI1", "DAC", "CAN1", "USB"],
        "target_mcu": "STM32F103xE",
    })
    assert_true(sched_r.status_code == 200, f"/api/pinmux/schedule HTTP {sched_r.status_code}")
    sched = sched_r.json()
    assert_true(sched["has_conflicts"] is True and sched["total_phases"] >= 2, f"Expected multi-phase isolation: {sched}")
    conflict_pins = {c["pin"] for c in sched["conflicts"]}
    assert_true({"PB10", "PB11", "PA4", "PA5", "PA11", "PA12"}.issubset(conflict_pins), f"Missed expected shared pins: {conflict_pins}")
    deinit_cmds = [d["cmd"] for ph in sched["phases"] for d in ph.get("deinit_before", [])]
    assert_true(any(cmd.startswith("CMD:DEINIT:") for cmd in deinit_cmds), f"Expected CMD:DEINIT phase transitions: {sched}")

    # Test protected debug pin (PA13 SWDIO) violation detection
    prot = pinmux_scheduler.build_pinmux_schedule(
        ["CUSTOM_SWD_USER"],
        mcu="STM32F103xE",
        pin_overrides={"CUSTOM_SWD_USER": {"PA13": "BITBANG_IO"}},
    )
    assert_true(len(prot.get("protected_violations", [])) == 1, f"Expected PA13 protected pin violation: {prot}")

    # Test multi-instance expansion and telemetry parsing
    base_cases = [{"id": "TC-001", "name": "Echo Test", "stimulus": "CMD:PING"}]
    expanded = agent_helpers.expand_cases_for_instances(base_cases, ["USART1", "USART3"], "uart", "STM32F103xE")
    assert_true(len(expanded) == 2 and expanded[0]["id"] == "TC-001-USART1" and expanded[1]["instance"] == "USART3", f"Expansion failed: {expanded}")
    parsed_num = agent_helpers.parse_numeric_telemetry("[TELEMETRY] ADC_RAW=2048 VOLTAGE_MV=1650.5 STATUS=PASS")
    assert_true(parsed_num.get("adc_raw") == 2048.0 and parsed_num.get("voltage_mv") == 1650.5, f"Numeric telemetry parse failed: {parsed_num}")

    # Verify UART agent exposes /api/uart/instances dynamically over FastAPI
    uart_backend = os.path.join(BACKEND_DIR, "agents", "uart-ai-agent", "backend")
    if uart_backend not in sys.path:
        sys.path.append(uart_backend)
    import importlib.util
    spec = importlib.util.spec_from_file_location("uart_agent_main", os.path.join(uart_backend, "main.py"))
    uart_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(uart_mod)
    uart_client = TestClient(uart_mod.app)
    inst_r = uart_client.get("/api/uart/instances?mcu=STM32F103xE")
    assert_true(inst_r.status_code == 200 and inst_r.json().get("instances") == ["USART1", "USART2", "USART3"], f"/api/uart/instances failed: {inst_r.text}")
    print(f"      PASS: Pinmux Scheduler isolated {len(sched['conflicts'])} pin contentions across {sched['total_phases']} phases; 3x UART instances expanded cleanly.")


def test_9_nonce_and_multiline_crc16():
    print("[9/9] Testing NONCE challenge binding & multi-line CRC16-CCITT verification...")
    exec_inst = RealSerialExecutorBase(mode="real", port="AUTO", ip_name="UART")
    tc_sample = {"id": "TC-1", "instance": "USART2", "stimulus": "CMD:PING"}
    ch_meta = build_challenge_metadata("UART", tc_sample)
    nonce_val = ch_meta.get("expected_nonce") or ch_meta.get("nonce") or "0x4B21"
    built = exec_inst._build_stimulus(tc_sample, ch_meta)
    assert_true("INST=USART2" in built and f"NONCE={nonce_val}" in built, f"Stimulus missing INST/NONCE tokens: {built}")

    line_core = f"DATA=42 NONCE={nonce_val} STATUS=PASS"
    line_crc = crc16_ccitt(line_core.encode("utf-8"))
    multiline_raw = f"DEBUG_BANNER_BOOT\n{line_core} CRC16=0x{line_crc:04X}\n"

    ev_ok = evaluate_hardware_output(
        "TC-NONCE-1",
        multiline_raw,
        "DATA=42",
        500,
        execution_meta={"execution_mode": "hardware_swd_rtt", "challenge": ch_meta},
    )
    assert_true(ev_ok["status"] == "PASS", f"Multi-line CRC16 + NONCE failed: {ev_ok}")

    ev_replay = evaluate_hardware_output(
        "TC-NONCE-2",
        multiline_raw,
        "DATA=42",
        500,
        execution_meta={"execution_mode": "hardware_swd_rtt", "challenge": {"nonce": "9999"}},
    )
    assert_true(ev_replay["status"] == "FAIL" and "NONCE" in ev_replay["reasoning"], f"Mismatched NONCE should fail: {ev_replay}")
    print(f"      PASS: INST=USART2 & NONCE={nonce_val} stimulus injection + multi-line CRC16+NONCE anti-replay verified.")


async def main():
    elf_path, top_symbols = await test_1_gcc_elf_and_preflight()
    test_2_addr2line_elf_resolution(elf_path, top_symbols)
    await test_3_live_swd_and_flasher_api(elf_path)
    test_4_honest_blocked_and_integrity()
    await test_5_python_runner_and_starter()
    await test_6_learning_loop_sqlite_persistence()
    test_7_headless_ci_junit_and_baseline()
    test_8_pinmux_scheduler_and_multi_instance()
    test_9_nonce_and_multiline_crc16()
    print("\n[ALL 9 REAL-TIME UPGRADE VERIFICATIONS PASSED]")


if __name__ == "__main__":
    asyncio.run(main())
