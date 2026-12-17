import httpx
import json
import time
import sys

c = httpx.Client(trust_env=False, timeout=150.0)
BASE = "http://127.0.0.1:8012"

# Wait for 8012 backend startup
for _ in range(15):
    try:
        r = c.get(f"{BASE}/health", timeout=2.0)
        if r.status_code == 200:
            print("Backend 8012 online:", r.json(), flush=True)
            break
    except Exception:
        time.sleep(1.0)
else:
    print("ERROR: Backend 8012 did not come online!", flush=True)
    sys.exit(1)

# ── Test A: Missing #defines + rogue semicolon + missing semicolon ──
broken_a = """#include <stdbool.h>

void delay(volatile uint32_t count) {
    while (count--) {
        __asm__("nop");
    }
}

int main(void);
{
    RCC_APB2ENR |= (1 << 4);
    GPIOC_CRH &= ~(0x0F << 20);
    GPIOC_CRH |=  (0x02 << 20);
    while (1) {
        GPIOC_ODR ^= (1 << 13);
        delay(800000)
    }
    return 0;
}
"""
print("\n[Test A] Calling /api/ide/analyze-and-fix on multi-defect code...", flush=True)
t0 = time.time()
res_a = c.post(f"{BASE}/api/ide/analyze-and-fix", json={
    "code": broken_a, "language": "c", "target_mcu": "STM32F103xE", "active_file": "main.c"
}).json()
print(f"Test A ({time.time()-t0:.2f}s) source={res_a.get('source')} verified={res_a.get('compiled_verified')} issues={len(res_a.get('issues', []))}", flush=True)
print("Summary:", res_a.get("summary"), flush=True)
comp_a = c.post(f"{BASE}/api/ide/compile", json={
    "code": res_a.get("fixed_code", ""), "language": "c", "target_mcu": "STM32F103xE"
}).json()
print("Compile fixed_code A -> success=", comp_a.get("success"), "errors=", comp_a.get("errors"), flush=True)
assert comp_a.get("success") is True, f"Test A fixed_code failed to compile: {comp_a.get('errors')}"

# ── Test B: Unavailable stm32f10x.h + RCC->APB2ENR CMSIS struct ──
broken_b = """#include "stm32f10x.h"
#include <stdint.h>

int main(void) {
    RCC->APB2ENR |= RCC_APB2ENR_IOPCEN;
    GPIOC->CRH &= ~(0xF << 20);
    GPIOC->CRH |=  (0x2 << 20);
    while (1) {
        GPIOC->ODR ^= (1U << 13);
        __NOP();
    }
    return 0;
}
"""
print("\n[Test B] Calling /api/ide/analyze-and-fix on CMSIS vendor-header code...", flush=True)
t0 = time.time()
res_b = c.post(f"{BASE}/api/ide/analyze-and-fix", json={
    "code": broken_b, "language": "c", "target_mcu": "STM32F103xE", "active_file": "main.c"
}).json()
print(f"Test B ({time.time()-t0:.2f}s) source={res_b.get('source')} verified={res_b.get('compiled_verified')}", flush=True)
comp_b = c.post(f"{BASE}/api/ide/compile", json={
    "code": res_b.get("fixed_code", ""), "language": "c", "target_mcu": "STM32F103xE"
}).json()
print("Compile fixed_code B -> success=", comp_b.get("success"), "errors=", comp_b.get("errors"), flush=True)
assert comp_b.get("success") is True, f"Test B fixed_code failed to compile: {comp_b.get('errors')}"

# ── Test C: Code Optimizer (Speed & Size) ──
working_c = comp_a.get("files_compiled") and res_a.get("fixed_code")
for goal in ["speed", "size"]:
    print(f"\n[Test C ({goal})] Calling /api/ide/optimize...", flush=True)
    t0 = time.time()
    opt_res = c.post(f"{BASE}/api/ide/optimize", json={
        "code": res_a["fixed_code"], "language": "c", "target_mcu": "STM32F103xE", "goal": goal, "active_file": "main.c"
    }).json()
    print(f"Optimize ({goal}) ({time.time()-t0:.2f}s) source={opt_res.get('source')} verified={opt_res.get('compiled_verified')} gain={opt_res.get('projected_gain')}", flush=True)
    comp_opt = c.post(f"{BASE}/api/ide/compile", json={
        "code": opt_res.get("optimized_code", ""), "language": "c", "target_mcu": "STM32F103xE", "optimization": "-O2" if goal=="speed" else "-Os"
    }).json()
    print(f"Compile optimized ({goal}) -> success={comp_opt.get('success')} errors={comp_opt.get('errors')}", flush=True)
    assert comp_opt.get("success") is True, f"Optimize ({goal}) failed to compile: {comp_opt.get('errors')}"

# ── Test D: Preflight & SWD Debugger & Frontend check ──
pre_res = c.post(f"{BASE}/api/ide/preflight", json={
    "code": "int main(void){ (*(volatile unsigned int*)0x4001100C) ^= (1<<13); return 0; }",
    "language": "c", "target_mcu": "STM32F103xE", "filename": "main.c"
}).json()
print("\n[Test D] Preflight critical count:", pre_res.get("critical"), "passed:", pre_res.get("passed"), flush=True)
dbg_res = c.get(f"{BASE}/api/debug/status").json()
print("Debug status probe_connected:", dbg_res.get("probe_connected"), "target_connected:", dbg_res.get("target_connected"), flush=True)
fe_res = c.get("http://localhost:5173", timeout=5.0)
print("Frontend HTTP status:", fe_res.status_code, flush=True)
assert fe_res.status_code == 200

# ── Test E: Exact 400+ line Screenshot Reproduction (`REG(I2C1_BASE + ...)` / `ADC1_BASE` + real errors) ──
header_defs = """#include <stdint.h>
#define RCC_CFGR      (*(volatile uint32_t *)(0x40021004UL))
#define RCC_APB2ENR   (*(volatile uint32_t *)(0x40021018UL))
#define RCC_APB1ENR   (*(volatile uint32_t *)(0x4002101CUL))
#define GPIOA_CRL     (*(volatile uint32_t *)(0x40010800UL))
#define GPIOB_CRL     (*(volatile uint32_t *)(0x40010C00UL))
#define GPIOB_ODR     (*(volatile uint32_t *)(0x40010C0CUL))

// ====================================================
// STM32F103C8T6 REGISTER DEFINITIONS
// ====================================================

// I2C
#define I2C_CR1       REG(I2C1_BASE + 0x00)
#define I2C_CR2       REG(I2C1_BASE + 0x04)
#define I2C_OAR1      REG(I2C1_BASE + 0x08)
#define I2C_DR        REG(I2C1_BASE + 0x10)
#define I2C_SR1       REG(I2C1_BASE + 0x14)
#define I2C_SR2       REG(I2C1_BASE + 0x18)
#define I2C_CCR       REG(I2C1_BASE + 0x1C)
#define I2C_TRISE     REG(I2C1_BASE + 0x20)

// ADC
#define ADC_SR        REG(ADC1_BASE + 0x00)
#define ADC_CR1       REG(ADC1_BASE + 0x04)
#define ADC_CR2       REG(ADC1_BASE + 0x08)
#define ADC_DR        REG(ADC1_BASE + 0x4C)
"""
filler_lines = "\n".join(f"// calibration table note line {i}" for i in range(1, 355))
body_defs = """
static uint8_t lut_samples[] = {10, 20, 40, 80};

int main(void) {
    RCC_APB2ENR |= (1U << 2) | (1U << 3) | (1U << 9);
    RCC_APB1ENR |= (1U << 21);
    I2C_CR1 |= (1U << 0);
    I2C_CR2 = 36U;
    ADC_CR2 |= (1U << 0);
    uint32_t avg = (ADC_DR + lut_samples[0]) / 2;
    i2c_pulse(avg)
    const char *tag = "STM32F103";
    volatile uint32_t n = (uint32_t)strlen(tag);
    (void)n;
    while (1) {
        GPIOB_ODR ^= (1U << 12);
    }
    return 0;
}

void i2c_pulse(uint32_t val) {
    I2C_DR = val & 0xFFU;
}
"""
broken_400 = header_defs + "\n" + filler_lines + "\n" + body_defs
print(f"\n[Test E] Large 400+ line file ({len(broken_400.splitlines())} lines) + REG/BASE + missing ; + forward proto + strlen...", flush=True)

cfg_prev = c.get(f"{BASE}/api/ai/rca/status").json()
prev_mode = cfg_prev.get("mode", "auto")
try:
    # Force local mode specifically to verify the local Ollama qwen3.5:4b surgical path doesn't timeout!
    mode_resp = c.post(f"{BASE}/api/ai/rca/mode", json={"mode": "local"}).json()
    print("Switched AI mode to:", mode_resp, flush=True)
    t0 = time.time()
    res_e = c.post(f"{BASE}/api/ide/analyze-and-fix", json={
        "code": broken_400, "language": "c", "target_mcu": "STM32F103xE", "active_file": "main.c"
    }).json()
    dt_e = time.time() - t0
    print(f"Test E Local ({dt_e:.2f}s) source={res_e.get('source')} verified={res_e.get('compiled_verified')} issues={len(res_e.get('issues', []))}", flush=True)
    print("Test E Summary:", res_e.get("summary"), flush=True)
    assert res_e.get("fixed_code"), "Test E returned empty fixed_code!"
    comp_e = c.post(f"{BASE}/api/ide/compile", json={
        "code": res_e["fixed_code"], "language": "c", "target_mcu": "STM32F103xE"
    }).json()
    print("Compile fixed_code E -> success=", comp_e.get("success"), "errors=", comp_e.get("errors"), flush=True)
    assert comp_e.get("success") is True, f"Test E fixed_code failed to compile: {comp_e.get('errors')}"

    for goal in ["speed", "size"]:
        t0 = time.time()
        opt_e = c.post(f"{BASE}/api/ide/optimize", json={
            "code": res_e["fixed_code"], "language": "c", "target_mcu": "STM32F103xE", "goal": goal, "active_file": "main.c"
        }).json()
        print(f"Optimize 400+ lines ({goal}) ({time.time()-t0:.2f}s) source={opt_e.get('source')} verified={opt_e.get('compiled_verified')} gain={opt_e.get('projected_gain')}", flush=True)
        comp_opt_e = c.post(f"{BASE}/api/ide/compile", json={
            "code": opt_e.get("optimized_code", ""), "language": "c", "target_mcu": "STM32F103xE", "optimization": "-O2" if goal=="speed" else "-Os"
        }).json()
        print(f"Compile optimized 400+ lines ({goal}) -> success={comp_opt_e.get('success')} errors={comp_opt_e.get('errors')}", flush=True)
        assert comp_opt_e.get("success") is True, f"Optimize 400+ lines ({goal}) failed to compile: {comp_opt_e.get('errors')}"

    # ── Test F: Local Ollama qwen3.5:4b surgical AI hunk repair on typo defect inside 400+ line file ──
    typo_400 = header_defs + "\n" + filler_lines + "\n" + """
int main(void) {
    uint32_t sample_rate = 1000U;
    RCC_APB2ENR |= (1U << 2);
    ADC_CR2 = sample_rat; // typo: should be sample_rate
    (void)sample_rate;
    return 0;
}
"""
    print("\n[Test F] Calling Local Ollama qwen3.5:4b surgical agent on 400+ line variable typo...", flush=True)
    t0 = time.time()
    res_f = c.post(f"{BASE}/api/ide/analyze-and-fix", json={
        "code": typo_400, "language": "c", "target_mcu": "STM32F103xE", "active_file": "main.c"
    }).json()
    print(f"Test F Local AI ({time.time()-t0:.2f}s) source={res_f.get('source')} verified={res_f.get('compiled_verified')} remaining={res_f.get('remaining_errors')}", flush=True)
    assert res_f.get("compiled_verified") is True, f"Test F Local AI failed: {res_f.get('remaining_errors')}"

    # ── Test G: 490-line game screenshot reproduction (blank line after missing `;` + rand + forward decls) ──
    game_filler = "\n".join(f"// game state frame buffer line {i}" for i in range(1, 455))
    game_490 = """#include <stdint.h>
""" + game_filler + """
static uint32_t score = 0;

int main(void) {
    uint32_t enemy = Random_Number() % 16U;
    if (score < 10U)
        delay_ms(250U);

    Game_Over_Screen()

    while (!Button_Pressed())
        delay_ms(20U);

    delay_ms(300U);
    (void)enemy;
    return 0;
}

uint32_t Random_Number(void) {
    return (uint32_t)rand();
}

int Button_Pressed(void) {
    return 1;
}

void delay_ms(uint32_t ms) {
    while (ms--) { __asm__ volatile ("nop"); }
}

void Game_Over_Screen(void) {
    score++;
}
"""
    print(f"\n[Test G] 490-line game file ({len(game_490.splitlines())} lines) + blank line before 'while' + rand + forward protos (local mode)...", flush=True)
    t0 = time.time()
    res_g = c.post(f"{BASE}/api/ide/analyze-and-fix", json={
        "code": game_490, "language": "c", "target_mcu": "STM32F103xE", "active_file": "main.c"
    }).json()
    dt_g = time.time() - t0
    print(f"Test G Local ({dt_g:.2f}s) source={res_g.get('source')} verified={res_g.get('compiled_verified')} remaining={res_g.get('remaining_errors')}", flush=True)
    assert dt_g < 45.0, f"Test G took too long ({dt_g:.2f}s)!"
    assert res_g.get("compiled_verified") is True, f"Test G failed: {res_g.get('remaining_errors')}"
finally:
    c.post(f"{BASE}/api/ai/rca/mode", json={"mode": prev_mode})

# ── Test H: C Memory / Pointer / Security / Master Error DB Schema ──
print("\n[Test H] C Pointer, Memory & Security Auto-Repair + Master DB Schema...", flush=True)
broken_c_mem = """#include <stdlib.h>
int main(void) {
    char buf[16];
    gets(buf);
    printf(buf);
    char *p = (char *)malloc(8);
    free(p);
    free(p);
    (*(uint32_t *)0x40021018UL) |= (1U << 4);
    return 0;
}
"""
res_h = c.post(f"{BASE}/api/ide/analyze-and-fix", json={
    "code": broken_c_mem, "language": "c", "target_mcu": "STM32F103xE", "active_file": "main.c"
}).json()
h_ids = [i.get("error_id") for i in res_h.get("issues", [])]
print("Test H issues error_ids:", h_ids, "fixed_code_present=", bool(res_h.get("fixed_code")), flush=True)
assert any(eid in h_ids for eid in ("C-MEM-004", "C-MEM-005", "C-RT-002", "C-MEM-007")), f"Missing C memory/security error_ids: {h_ids}"
assert "fgets(buf" in (res_h.get("fixed_code") or ""), "gets() was not hardened to fgets()"

# ── Test I: C++14 STL + OOP + new[]/delete Auto-Repair & Real arm-none-eabi-g++ Compile/Link ──
print("\n[Test I] C++ STL/OOP/Memory Auto-Repair + Real arm-none-eabi-g++ Link...", flush=True)
broken_cpp = """class SensorBase {
public:
    virtual ~SensorBase() = default;
    virtual int read() = 0;
};
class TempSensor : public SensorBase {
public:
    int read() override { return 25; }
};
int main(void) {
    std::vector<int> vals{10, 20, 30};
    std::unique_ptr<TempSensor> s(new TempSensor());
    int *arr = new int[4];
    delete arr;
    return vals[0] + s->read()
}
"""
res_i = c.post(f"{BASE}/api/ide/analyze-and-fix", json={
    "code": broken_cpp, "language": "cpp", "target_mcu": "STM32F103xE", "active_file": "main.cpp"
}).json()
i_ids = [i.get("error_id") for i in res_i.get("issues", [])]
print("Test I verified=", res_i.get("compiled_verified"), "error_ids=", i_ids, "remaining=", res_i.get("remaining_errors"), flush=True)
assert res_i.get("compiled_verified") is True, f"Test I C++ failed: {res_i.get('remaining_errors')}"
assert "delete[] arr;" in (res_i.get("fixed_code") or ""), "new[]/delete mismatch was not repaired to delete[] arr;"

# ── Test J: Python Syntax, Scope, Mutable Default, None Identity & Async Repair ──
print("\n[Test J] Python AST, Scope, Data & Async Auto-Repair...", flush=True)
broken_py = """def append_val(v, items=[]):
\titems.append(v)
\treturn math.sqrt(v)

async def worker():
\ttime.sleep(0.1)
\tif items_ok = True:
\t\treturn 1
\treturn 0

async def runner():
\tworker()
"""
res_j = c.post(f"{BASE}/api/ide/analyze-and-fix", json={
    "code": broken_py, "language": "python", "target_mcu": "STM32F103xE", "active_file": "script.py"
}).json()
j_ids = [i.get("error_id") for i in res_j.get("issues", [])]
print("Test J verified=", res_j.get("compiled_verified"), "error_ids=", j_ids, "remaining=", res_j.get("remaining_errors"), flush=True)
assert res_j.get("compiled_verified") is True, f"Test J Python failed: {res_j.get('remaining_errors')}"
fixed_py = res_j.get("fixed_code") or ""
assert "import math" in fixed_py and "await asyncio.sleep" in fixed_py and "await worker()" in fixed_py, f"Python auto-fixes incomplete:\n{fixed_py}"

# ── Test K: Hardware Preflight Audit (ISR Blocking + DMA CNDTR + IWDG + Flash) ──
print("\n[Test K] Hardware Preflight Rules (ISR, DMA, IWDG, Flash, Pinmux)...", flush=True)
hw_hazard_c = """#include <stdint.h>
void TIM2_IRQHandler(void) { delay_ms(50); }
int main(void) {
    FLASH_CR |= 1;
    IWDG_KR = 0xCCCC;
    DMA1_Channel1_CCR |= 1;
    return 0;
}
"""
pre_k = c.post(f"{BASE}/api/ide/preflight", json={
    "code": hw_hazard_c, "language": "c", "target_mcu": "STM32F103xE", "filename": "main.c"
}).json()
rules_k = [chk.get("rule") for chk in pre_k.get("checks", [])]
print("Test K preflight critical=", pre_k.get("critical"), "rules=", rules_k, flush=True)
assert pre_k.get("critical", 0) >= 2, f"Expected ISR/DMA critical rules, got: {rules_k}"

# ── Test L: Standalone main.c + Unused Default telemetry.c/h Must Compile Cleanly (No False multiple definition / Pin Contention) ──
print("\n[Test L] Standalone main.c alongside orphaned default telemetry.c/h...", flush=True)
standalone_main = """#include <stdint.h>
#define ADC1_CR2 (*(volatile uint32_t *)0x40012408UL)
#define RCC_APB2ENR (*(volatile uint32_t *)0x40021018UL)
void delay_ms(uint32_t ms) { while (ms--) { __asm__ volatile ("nop"); } }
int main(void) {
    RCC_APB2ENR |= (1U << 9);
    ADC1_CR2 |= 1U;
    delay_ms(10);
    return 0;
}
"""
orphan_telemetry_h = "#include <stdint.h>\nvoid uart2_init(uint32_t baud);\nvoid delay_ms(uint32_t ms);\n"
orphan_telemetry_c = """#include "telemetry.h"
#define USART2_BRR (*(volatile uint32_t *)0x40004408UL)
void delay_ms(uint32_t ms) { while (ms--) { __asm__("nop"); } }
void uart2_init(uint32_t baud) { (void)baud; USART2_BRR = 0x0138; }
"""
res_l = c.post(f"{BASE}/api/ide/compile", json={
    "files": {"main.c": standalone_main, "telemetry.h": orphan_telemetry_h, "telemetry.c": orphan_telemetry_c},
    "code": standalone_main, "filename": "main.c", "language": "c", "target_mcu": "STM32F103xE"
}).json()
print("Test L compile success=", res_l.get("success"), "pruned=", res_l.get("pruned_files"), "errors=", res_l.get("errors"), flush=True)
assert res_l.get("success") is True, f"Test L false failure: {res_l.get('errors')}"
assert "telemetry.c" in (res_l.get("pruned_files") or []), "Orphaned telemetry.c should be auto-isolated"

# ── Test M: True Multi-File Project Must Keep Referenced telemetry.c ──
print("\n[Test M] Referenced multi-file main.c + telemetry.c/h preserved...", flush=True)
linked_main = """#include <stdint.h>
#include "telemetry.h"
int main(void) {
    uart2_init(115200);
    delay_ms(5);
    return 0;
}
"""
res_m = c.post(f"{BASE}/api/ide/compile", json={
    "files": {"main.c": linked_main, "telemetry.h": orphan_telemetry_h, "telemetry.c": orphan_telemetry_c},
    "code": linked_main, "filename": "main.c", "language": "c", "target_mcu": "STM32F103xE"
}).json()
print("Test M compile success=", res_m.get("success"), "pruned=", res_m.get("pruned_files"), flush=True)
assert res_m.get("success") is True and not res_m.get("pruned_files"), f"Test M failed: {res_m.get('errors')}"

# ── Test N: Valid Code Defining Custom memcpy + Escaped Quotes inside String Literal ──
print("\n[Test N] Custom memcpy (weak startup yield) + Valid Escaped Strings...", flush=True)
valid_custom = """#include <stdint.h>
#include <stddef.h>
void *memcpy(void *d, const void *s, size_t n) {
    uint8_t *dp = (uint8_t *)d; const uint8_t *sp = (const uint8_t *)s;
    while (n--) *dp++ = *sp++;
    return d;
}
int main(void) {
    const char *json = "{\\"status\\":\\"ok\\"}\\n";
    char buf[20];
    memcpy(buf, json, 4);
    (void)buf;
    return 0;
}
"""
res_n = c.post(f"{BASE}/api/ide/compile", json={
    "code": valid_custom, "filename": "main.c", "language": "c", "target_mcu": "STM32F103xE"
}).json()
print("Test N compile success=", res_n.get("success"), "errors=", res_n.get("errors"), flush=True)
assert res_n.get("success") is True, f"Test N custom memcpy failed: {res_n.get('errors')}"
res_n_ai = c.post(f"{BASE}/api/ide/analyze-and-fix", json={
    "code": valid_custom, "active_file": "main.c", "language": "c", "target_mcu": "STM32F103xE"
}).json()
assert res_n_ai.get("compiled_verified") is True and res_n_ai.get("fixed_code") is None, f"Test N falsely modified clean code: {res_n_ai.get('issues')}"

print("\nALL E2E VERIFICATION CHECKS (A-N) PASSED CLEANLY!", flush=True)
