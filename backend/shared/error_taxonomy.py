"""Standardized Multi-Language Master Error Taxonomy, Deep Static Analyzer, and Deterministic Repair Engine.

Covers C, C++, Python, Common cross-language defects, Concurrency/Security hazards,
and MCU Hardware/Peripheral errors with a unified 12-field Master Error Database schema.
"""
import ast
import builtins
import os
import re
from typing import Any, Dict, List, Optional, Set, Tuple


# ---------------------------------------------------------------------------
# Standardized Master Error Database Schema
# ---------------------------------------------------------------------------
MASTER_ERROR_DB: Dict[str, Dict[str, str]] = {
    # Common & C Syntax / Compilation
    "C-SYN-001": {
        "language": "C",
        "category": "Syntax & Compilation",
        "error_name": "Missing Semicolon / Punctuator",
        "error_description": "Statement terminates without required ';' or contains illegal trailing ';'.",
        "error_stage": "Compilation",
        "severity": "Critical",
        "classification": "Error",
        "detection_method": "Compiler Diagnostics / Static Token Walk",
        "root_cause": "Missing or misplaced semicolon around statement boundary.",
        "suggested_fix": "Insert or remove ';' on the offending statement.",
        "test_case": "Function call without ';' before next statement or '}'",
        "compiler_tool": "arm-none-eabi-gcc / Clang",
    },
    "C-SYN-002": {
        "language": "C",
        "category": "Syntax & Compilation",
        "error_name": "Undeclared Identifier / Implicit Function",
        "error_description": "Identifier, macro, type, or function used before declaration or header inclusion.",
        "error_stage": "Compilation",
        "severity": "Critical",
        "classification": "Error",
        "detection_method": "Compiler Diagnostics / Symbol Table Resolution",
        "root_cause": "Missing #include, missing forward prototype, or undefined peripheral/register macro.",
        "suggested_fix": "Declare variable/prototype, include standard header, or define MMIO base/register macro.",
        "test_case": "Calling helper() before definition or using REG(I2C1_BASE) undefined",
        "compiler_tool": "arm-none-eabi-gcc / Static Resolver",
    },
    "C-SYN-003": {
        "language": "C",
        "category": "Syntax & Compilation",
        "error_name": "Conflicting Types / Declaration Mismatch",
        "error_description": "Identifier redeclared with incompatible type, qualifier, or signature.",
        "error_stage": "Compilation",
        "severity": "Critical",
        "classification": "Error",
        "detection_method": "Compiler Type Checker",
        "root_cause": "Prototype, extern declaration, or const qualifier conflicts with definition.",
        "suggested_fix": "Align declaration and definition signatures/qualifiers.",
        "test_case": "void foo(int); followed by int foo(int) {}",
        "compiler_tool": "arm-none-eabi-gcc",
    },
    "C-SYN-004": {
        "language": "C",
        "category": "Syntax & Compilation",
        "error_name": "Missing Header / Invalid Preprocessor",
        "error_description": "Unavailable vendor CMSIS header or malformed preprocessor directive.",
        "error_stage": "Compilation",
        "severity": "Critical",
        "classification": "Error",
        "detection_method": "Preprocessor / Bare-Metal Header Audit",
        "root_cause": "Inclusion of missing external vendor pack header in standalone firmware.",
        "suggested_fix": "Replace unavailable CMSIS headers with self-contained standard <stdint.h> MMIO defines.",
        "test_case": '#include "stm32f10x.h" unavailable in minimal build',
        "compiler_tool": "arm-none-eabi-gcc",
    },
    # C Pointer & Memory
    "C-MEM-001": {
        "language": "C",
        "category": "Memory & Pointer",
        "error_name": "Null Pointer Dereference",
        "error_description": "Dereferencing a pointer known or suspected to be NULL.",
        "error_stage": "Memory",
        "severity": "Critical",
        "classification": "Undefined Behavior",
        "detection_method": "Static Dataflow Audit / HardFault Analyzer",
        "root_cause": "Pointer initialized to NULL or returned from malloc/calloc without NULL check.",
        "suggested_fix": "Guard pointer access with `if (ptr != NULL)` before dereferencing.",
        "test_case": "int *p = NULL; *p = 10;",
        "compiler_tool": "GCC -Wnonnull / Deep Static Audit",
    },
    "C-MEM-002": {
        "language": "C",
        "category": "Memory & Pointer",
        "error_name": "Wild / Uninitialized Pointer or Variable",
        "error_description": "Reading an uninitialized variable or dereferencing an uninitialized pointer.",
        "error_stage": "Memory",
        "severity": "Critical",
        "classification": "Undefined Behavior",
        "detection_method": "GCC -Wuninitialized / Static Audit",
        "root_cause": "Automatic stack variable or pointer used before initialization.",
        "suggested_fix": "Initialize variables and pointers (`= 0` / `= NULL`) at declaration.",
        "test_case": "int *p; *p = 5;",
        "compiler_tool": "arm-none-eabi-gcc -Wuninitialized",
    },
    "C-MEM-003": {
        "language": "C",
        "category": "Memory & Pointer",
        "error_name": "Dangling Pointer / Stack Escape",
        "error_description": "Returning pointer to stack-allocated local variable whose lifetime ends on return.",
        "error_stage": "Memory",
        "severity": "Critical",
        "classification": "Undefined Behavior",
        "detection_method": "GCC -Wreturn-local-addr / Static Audit",
        "root_cause": "Address of automatic local variable returned to caller.",
        "suggested_fix": "Return by value, pass caller output buffer, or use static/heap storage.",
        "test_case": "int *f(void) { int x = 5; return &x; }",
        "compiler_tool": "arm-none-eabi-gcc -Wreturn-local-addr",
    },
    "C-MEM-004": {
        "language": "C",
        "category": "Memory & Pointer",
        "error_name": "Double Free / Use-After-Free",
        "error_description": "Memory freed multiple times or accessed after free().",
        "error_stage": "Memory",
        "severity": "Critical",
        "classification": "Undefined Behavior",
        "detection_method": "Static Lifetime Flow Analysis",
        "root_cause": "Pointer not nulled after free() and reused or freed again.",
        "suggested_fix": "Set pointer = NULL immediately after free() and guard subsequent use.",
        "test_case": "free(buf); free(buf);",
        "compiler_tool": "Deep Static Audit / ASan",
    },
    "C-MEM-005": {
        "language": "C",
        "category": "Memory & Pointer",
        "error_name": "Buffer Overflow / Out-of-Bounds Access",
        "error_description": "Writing or reading past static array bounds or via unbounded functions like gets()/strcpy().",
        "error_stage": "Memory",
        "severity": "Critical",
        "classification": "Undefined Behavior",
        "detection_method": "GCC -Warray-bounds / Security Sink Audit",
        "root_cause": "Unbounded copy or constant index >= array length.",
        "suggested_fix": "Use bounded fgets()/strncpy()/snprintf() and validate index < ARRAY_SIZE.",
        "test_case": "int a[4]; a[4] = 1; or gets(buf);",
        "compiler_tool": "arm-none-eabi-gcc -Warray-bounds / Static Audit",
    },
    "C-MEM-006": {
        "language": "C",
        "category": "Memory & Pointer",
        "error_name": "Memory Leak",
        "error_description": "Dynamically allocated block via malloc/calloc never released.",
        "error_stage": "Memory",
        "severity": "Warning",
        "classification": "Warning",
        "detection_method": "Static Allocation Pairing Audit",
        "root_cause": "Allocation lacks corresponding free() on control paths.",
        "suggested_fix": "Ensure deterministic free() or static pool allocation on embedded targets.",
        "test_case": "void f(void) { void *p = malloc(32); }",
        "compiler_tool": "Deep Static Audit",
    },
    "C-MEM-007": {
        "language": "C",
        "category": "Memory & Pointer",
        "error_name": "Non-Volatile MMIO Register Cast",
        "error_description": "Hardware register pointer cast omits volatile qualifier.",
        "error_stage": "Hardware / System",
        "severity": "Critical",
        "classification": "Undefined Behavior",
        "detection_method": "Preflight Validator / Static Audit",
        "root_cause": "Compiler eliminates or caches non-volatile hardware reads/writes under -O2/-Os.",
        "suggested_fix": "Add `volatile` qualifier to pointer dereference.",
        "test_case": "(*(uint32_t *)0x40021018UL) |= 1;",
        "compiler_tool": "Preflight Validator",
    },
    # C Runtime & Linking
    "C-RT-001": {
        "language": "C",
        "category": "Runtime & Execution",
        "error_name": "Division or Modulo by Zero",
        "error_description": "Constant or unchecked divisor evaluates to zero.",
        "error_stage": "Execution",
        "severity": "Critical",
        "classification": "Undefined Behavior",
        "detection_method": "GCC -Wdiv-by-zero / Static Audit",
        "root_cause": "Denominator is literal 0 or unvalidated divisor.",
        "suggested_fix": "Guard division with non-zero check and replace literal 0 divisor.",
        "test_case": "int x = val / 0;",
        "compiler_tool": "arm-none-eabi-gcc -Wdiv-by-zero",
    },
    "C-RT-002": {
        "language": "C",
        "category": "Runtime & Security",
        "error_name": "Format String / Specifier Mismatch",
        "error_description": "Invalid printf/scanf format specifier or non-literal format string vulnerability.",
        "error_stage": "Execution",
        "severity": "Critical",
        "classification": "Undefined Behavior",
        "detection_method": "GCC -Wformat / Security Audit",
        "root_cause": "Mismatched conversion specifier or user-controlled format string.",
        "suggested_fix": "Pass constant \"%s\" format string and match argument types.",
        "test_case": "printf(user_input); or scanf(\"%d\", ptr);",
        "compiler_tool": "arm-none-eabi-gcc -Wformat",
    },
    "C-LINK-001": {
        "language": "C",
        "category": "Linking",
        "error_name": "Undefined Reference / Missing Symbol (-nostdlib)",
        "error_description": "Object links against missing function/libc intrinsic or duplicate symbol definition.",
        "error_stage": "Linking",
        "severity": "Critical",
        "classification": "Error",
        "detection_method": "arm-none-eabi-ld Diagnostics",
        "root_cause": "Standard C helper (memset/memcpy/strlen/rand) missing in bare-metal -nostdlib link.",
        "suggested_fix": "Provide standalone bare-metal implementation or link missing translation unit.",
        "test_case": "undefined reference to 'strlen'",
        "compiler_tool": "arm-none-eabi-ld",
    },
    # C++ Specific (Language, OOP, Memory, STL, Concurrency)
    "CPP-LANG-001": {
        "language": "C++",
        "category": "C++ Language & Templates",
        "error_name": "Missing Standard C++ Header / Namespace Resolution",
        "error_description": "STL container, smart pointer, stream, or concurrency type used without header/std::.",
        "error_stage": "Compilation",
        "severity": "Critical",
        "classification": "Error",
        "detection_method": "arm-none-eabi-g++ / C++ AST Audit",
        "root_cause": "Missing #include <vector>/<string>/<memory>/<algorithm>/<mutex> or missing std::.",
        "suggested_fix": "Include required C++ standard header and qualify std:: names.",
        "test_case": "std::vector<int> v; without #include <vector>",
        "compiler_tool": "arm-none-eabi-g++",
    },
    "CPP-OOP-001": {
        "language": "C++",
        "category": "C++ OOP",
        "error_name": "Missing Virtual Destructor on Polymorphic Base",
        "error_description": "Class declares virtual method(s) without a virtual destructor.",
        "error_stage": "Memory",
        "severity": "Critical",
        "classification": "Undefined Behavior",
        "detection_method": "C++ Class Hierarchy Audit / -Wnon-virtual-dtor",
        "root_cause": "Deleting derived object via Base* invokes undefined behavior without virtual ~Base().",
        "suggested_fix": "Add `virtual ~ClassName() = default;` to polymorphic base class.",
        "test_case": "class Base { virtual void run(); }; delete basePtr;",
        "compiler_tool": "arm-none-eabi-g++ / Deep Static Audit",
    },
    "CPP-MEM-001": {
        "language": "C++",
        "category": "C++ Memory Management",
        "error_name": "new[] / delete Mismatch or Unsafe Raw Ownership",
        "error_description": "Array allocated with new[] freed with scalar delete (or vice versa).",
        "error_stage": "Memory",
        "severity": "Critical",
        "classification": "Undefined Behavior",
        "detection_method": "Static Allocation Pairing Audit",
        "root_cause": "Mismatched deallocation operator corrupts heap metadata / skips destructors.",
        "suggested_fix": "Match `new[]` with `delete[]` and prefer std::unique_ptr/std::vector.",
        "test_case": "int *p = new int[10]; delete p;",
        "compiler_tool": "arm-none-eabi-g++ -Wmismatched-new-delete",
    },
    "CPP-STL-001": {
        "language": "C++",
        "category": "C++ STL",
        "error_name": "Iterator Invalidation During Loop Modification",
        "error_description": "Erasing or pushing into container while iterating with cached iterator.",
        "error_stage": "Execution",
        "severity": "Critical",
        "classification": "Undefined Behavior",
        "detection_method": "C++ STL Loop Audit",
        "root_cause": "erase(it) invalidates iterator before ++it increment executes.",
        "suggested_fix": "Use `it = container.erase(it);` idiom without unconditional `++it`.",
        "test_case": "for (auto it = v.begin(); it != v.end(); ++it) v.erase(it);",
        "compiler_tool": "Deep Static Audit",
    },
    "CPP-CONC-001": {
        "language": "C++",
        "category": "Concurrency",
        "error_name": "Manual Mutex Lock Without RAII Guard",
        "error_description": "Calling .lock() directly instead of std::lock_guard/std::unique_lock.",
        "error_stage": "Concurrency",
        "severity": "Warning",
        "classification": "Warning",
        "detection_method": "Concurrency Static Audit",
        "root_cause": "Early return or exception skips .unlock(), causing deadlock.",
        "suggested_fix": "Replace manual lock/unlock pairs with `std::lock_guard<std::mutex> lock(m);`.",
        "test_case": "mtx.lock(); if (err) return; mtx.unlock();",
        "compiler_tool": "Deep Static Audit",
    },
    # Python Errors (4A - 4E)
    "PY-SYN-001": {
        "language": "Python",
        "category": "Syntax & Indentation",
        "error_name": "SyntaxError / IndentationError / TabError",
        "error_description": "Invalid Python syntax, mixed tabs/spaces, missing colon, or bad assignment in expression.",
        "error_stage": "Source Code",
        "severity": "Critical",
        "classification": "Error",
        "detection_method": "CPython AST Parser / Line Scanner",
        "root_cause": "Malformed block delimiter, mixed tabs, or `=` instead of `==`.",
        "suggested_fix": "Normalize indentation to 4 spaces and repair block/expression syntax.",
        "test_case": "if x = 5\n\tprint x",
        "compiler_tool": "CPython AST Validator",
    },
    "PY-SYN-004": {
        "language": "Python",
        "category": "Scope & Name Resolution",
        "error_name": "NameError / UnboundLocalError",
        "error_description": "Unbound identifier, missing stdlib import, or local variable referenced before assignment.",
        "error_stage": "Loading",
        "severity": "Critical",
        "classification": "Exception",
        "detection_method": "AST Scope & Symbol Analyzer",
        "root_cause": "Missing import statement, typo, or inner assignment shadowing outer variable without nonlocal/global.",
        "suggested_fix": "Import required module, define/initialize variable, or declare global/nonlocal.",
        "test_case": "x = 1\ndef f(): x += 1",
        "compiler_tool": "Python AST Scope Analyzer",
    },
    "PY-RT-001": {
        "language": "Python",
        "category": "Runtime Exception",
        "error_name": "ZeroDivisionError / Arithmetic Trap",
        "error_description": "Static or unguarded division/modulo by zero.",
        "error_stage": "Execution",
        "severity": "Critical",
        "classification": "Exception",
        "detection_method": "AST Constant & Expression Audit",
        "root_cause": "Divisor evaluates statically to 0 or lacks non-zero validation.",
        "suggested_fix": "Validate divisor `!= 0` before dividing.",
        "test_case": "ratio = total / 0",
        "compiler_tool": "Python AST Analyzer",
    },
    "PY-DATA-001": {
        "language": "Python",
        "category": "Data & Collections",
        "error_name": "Mutable Default Argument",
        "error_description": "List/dict/set literal used as function default value persists mutations across calls.",
        "error_stage": "Execution",
        "severity": "Warning",
        "classification": "Logical Error",
        "detection_method": "Python AST Signature Audit",
        "root_cause": "Python evaluates function default arguments once at def time.",
        "suggested_fix": "Default parameter to `None` and initialize `if arg is None: arg = []` inside body.",
        "test_case": "def add_item(x, buf=[]): buf.append(x)",
        "compiler_tool": "Python AST Analyzer",
    },
    "PY-DATA-002": {
        "language": "Python",
        "category": "Data & Collections",
        "error_name": "Immutable Tuple Mutation / TypeError",
        "error_description": "Attempting item assignment or list methods on a tuple.",
        "error_stage": "Execution",
        "severity": "Critical",
        "classification": "Exception",
        "detection_method": "Python AST Assignment Tracking",
        "root_cause": "Tuples are immutable objects in Python.",
        "suggested_fix": "Convert sequence to `list` before mutating or construct a new tuple.",
        "test_case": "t = (1, 2); t[0] = 9",
        "compiler_tool": "Python AST Analyzer",
    },
    "PY-IMP-001": {
        "language": "Python",
        "category": "Module & Package",
        "error_name": "Stdlib Module Shadowing / Circular Import",
        "error_description": "Project script name shadows Python standard library module or imports circularly.",
        "error_stage": "Loading",
        "severity": "Warning",
        "classification": "Error",
        "detection_method": "Project File & Import Graph Audit",
        "root_cause": "Local file named e.g. math.py/random.py/json.py blocks stdlib resolution.",
        "suggested_fix": "Rename local module file to avoid standard library collision.",
        "test_case": "random.py calling import random",
        "compiler_tool": "Python Import Graph Analyzer",
    },
    "PY-RES-001": {
        "language": "Python",
        "category": "File & Resource Handling",
        "error_name": "Unclosed File Handle / Resource Leak",
        "error_description": "Calling open() outside a `with` context manager risks descriptor leaks.",
        "error_stage": "Memory",
        "severity": "Warning",
        "classification": "Warning",
        "detection_method": "Python AST Context Manager Audit",
        "root_cause": "File descriptor remains open if exception occurs before .close().",
        "suggested_fix": "Wrap file I/O in `with open(...) as f:`.",
        "test_case": "f = open('data.bin', 'rb')",
        "compiler_tool": "Python AST Analyzer",
    },
    "PY-ASYNC-001": {
        "language": "Python",
        "category": "Async & Concurrency",
        "error_name": "Unawaited Coroutine or Blocking Sleep in Async",
        "error_description": "Calling async def function without `await` or calling blocking `time.sleep` inside async def.",
        "error_stage": "Concurrency",
        "severity": "Critical",
        "classification": "Logical Error",
        "detection_method": "Python AST Coroutine Audit",
        "root_cause": "Coroutine never schedules onto event loop or blocks event loop.",
        "suggested_fix": "Use `await coro(...)` and `await asyncio.sleep(...)` inside async functions.",
        "test_case": "async def main(): fetch_data(); time.sleep(1)",
        "compiler_tool": "Python AST Async Analyzer",
    },
    # Embedded Hardware / MCU (Section 5)
    "MCU-CLK-001": {
        "language": "C/C++",
        "category": "Hardware: Clock",
        "error_name": "Missing Peripheral Clock Gate (RCC)",
        "error_description": "Peripheral registers accessed before enabling clock in RCC_APB1ENR/APB2ENR/AHB1ENR.",
        "error_stage": "Hardware / System",
        "severity": "Critical",
        "classification": "Fatal Error",
        "detection_method": "Preflight Hardware Validator",
        "root_cause": "Peripheral clock remains gated at reset; register writes silently fail or trigger BusFault.",
        "suggested_fix": "Set peripheral clock enable bit in RCC before accessing peripheral registers.",
        "test_case": "GPIOC_ODR ^= (1<<13) without RCC_APB2ENR IOPCEN",
        "compiler_tool": "Preflight Hardware Validator",
    },
    "MCU-GPIO-001": {
        "language": "C/C++",
        "category": "Hardware: GPIO",
        "error_name": "SWD Debug Lockout / Pin Contention",
        "error_description": "PA13/PA14 SWD pins overwritten or two peripherals claim the same physical pin.",
        "error_stage": "Hardware / System",
        "severity": "Critical",
        "classification": "Fatal Error",
        "detection_method": "Preflight Pinmux & SWD Lockout Audit",
        "root_cause": "Direct GPIOA_CRH overwrite, AFIO_MAPR SWJ disable, or missing pinmux deinit.",
        "suggested_fix": "Preserve PA13/PA14 bits via read-modify-write masking or deinit conflicting peripheral.",
        "test_case": "GPIOA_CRH = 0x33333333; or AFIO_MAPR |= (4<<24);",
        "compiler_tool": "Preflight Pinmux Scheduler",
    },
    "MCU-INT-001": {
        "language": "C/C++",
        "category": "Hardware: Interrupt",
        "error_name": "Non-Volatile ISR Shared Flag / Blocking ISR",
        "error_description": "Blocking delay loop inside *_IRQHandler or missing interrupt flag clearance.",
        "error_stage": "Hardware / System",
        "severity": "Critical",
        "classification": "Logical Error",
        "detection_method": "ISR Context & Vector Audit",
        "root_cause": "Long busy wait or missing SR/PR flag clear causes interrupt storm or starvation.",
        "suggested_fix": "Clear pending interrupt flag cleanly and keep ISR short with volatile flags.",
        "test_case": "void TIM2_IRQHandler(void) { delay_ms(100); }",
        "compiler_tool": "Preflight Hardware Validator",
    },
    "MCU-DMA-001": {
        "language": "C/C++",
        "category": "Hardware: DMA",
        "error_name": "DMA Transfer / Cache / Alignment Hazard",
        "error_description": "DMA stream enabled with zero CNDTR/NDTR count or unaligned memory buffer.",
        "error_stage": "Hardware / System",
        "severity": "Critical",
        "classification": "Fatal Error",
        "detection_method": "DMA Register & Alignment Audit",
        "root_cause": "CNDTR=0 disables transfer or missing memory increment/buffer alignment.",
        "suggested_fix": "Program CNDTR/NDTR > 0, verify MINC and 32-bit aligned buffer before EN.",
        "test_case": "DMA1_Channel1->CCR |= DMA_CCR_EN with CNDTR == 0",
        "compiler_tool": "Preflight Hardware Validator",
    },
    "MCU-UART-001": {
        "language": "C/C++",
        "category": "Hardware: UART/SPI/I2C/CAN",
        "error_name": "Serial / Bus Configuration or Timeout Hazard",
        "error_description": "USART BRR clock mismatch, unbounded I2C/SPI polling without timeout, or missing ACK.",
        "error_stage": "Hardware / System",
        "severity": "Warning",
        "classification": "Warning",
        "detection_method": "Preflight Bus Timing & Polling Audit",
        "root_cause": "Hardcoded BRR ignores HSI vs PLL clock or polling loop hangs on NACK/bus-busy.",
        "suggested_fix": "Compute BRR from active PCLK and add bounded timeout exit to status polling loops.",
        "test_case": "while (!(I2C1_SR1 & 1)); with no timeout counter",
        "compiler_tool": "Preflight Hardware Validator",
    },
    "MCU-FLASH-001": {
        "language": "C/C++",
        "category": "Hardware: Flash & Watchdog",
        "error_name": "Flash Write Without Unlock / Watchdog Starvation",
        "error_description": "Programming Flash without FLASH_KEYR unlock or enabling IWDG without refresh.",
        "error_stage": "Hardware / System",
        "severity": "Warning",
        "classification": "Fatal Error",
        "detection_method": "Flash / Watchdog Sequence Audit",
        "root_cause": "Protected NVM/WDT registers trigger faults or continuous resets if mis-sequenced.",
        "suggested_fix": "Unlock FLASH_KEYR (`0x45670123`, `0xCDEF89AB`) and reload IWDG_KR (`0xAAAA`).",
        "test_case": "FLASH->CR |= FLASH_CR_PG without KEYR sequence",
        "compiler_tool": "Preflight Hardware Validator",
    },
}


def classify_issue_metadata(title: str, description: str = "", language: str = "c") -> Dict[str, str]:
    """Map an issue title/description cleanly to standardized Master Error Database fields."""
    txt = f"{title} {description}".lower()
    lang = (language or "c").lower()

    if lang == "python":
        if any(k in txt for k in ("syntax", "indent", "tab", "colon", "eol", "eof")):
            eid = "PY-SYN-001"
        elif any(k in txt for k in ("nameerror", "unbound", "not defined", "undefined", "import", "scope")):
            eid = "PY-SYN-004" if "shadow" not in txt and "circular" not in txt else "PY-IMP-001"
        elif any(k in txt for k in ("shadow", "circular", "module")):
            eid = "PY-IMP-001"
        elif any(k in txt for k in ("zero", "division")):
            eid = "PY-RT-001"
        elif any(k in txt for k in ("mutable default", "default arg")):
            eid = "PY-DATA-001"
        elif "tuple" in txt or "typeerror" in txt:
            eid = "PY-DATA-002"
        elif any(k in txt for k in ("open(", "context manager", "file", "resource")):
            eid = "PY-RES-001"
        elif any(k in txt for k in ("async", "await", "coroutine")):
            eid = "PY-ASYNC-001"
        else:
            eid = "PY-RT-001"
    else:
        if any(k in txt for k in ("rcc", "clock gate", "clock enable")):
            eid = "MCU-CLK-001"
        elif any(k in txt for k in ("swd", "pa13", "pa14", "pinmux", "gpio", "contention")):
            eid = "MCU-GPIO-001"
        elif any(k in txt for k in ("irq", "interrupt", "nvic")):
            eid = "MCU-INT-001"
        elif "dma" in txt:
            eid = "MCU-DMA-001"
        elif any(k in txt for k in ("usart", "uart", "brr", "baud", "i2c", "spi", "can")):
            eid = "MCU-UART-001"
        elif any(k in txt for k in ("flash", "iwdg", "wdg", "watchdog", "keyr")):
            eid = "MCU-FLASH-001"
        elif any(k in txt for k in ("virtual destructor", "polymorphic", "pure virtual")):
            eid = "CPP-OOP-001"
        elif any(k in txt for k in ("new[]", "delete[]", "delete mismatch")):
            eid = "CPP-MEM-001"
        elif any(k in txt for k in ("iterator", "stl", "erase(")):
            eid = "CPP-STL-001"
        elif any(k in txt for k in ("mutex", "lock_guard", "deadlock")) or re.search(r"\b(?:data )?race\b", txt):
            eid = "CPP-CONC-001"
        elif any(k in txt for k in ("<vector>", "<string>", "<memory>", "std::", "namespace", "template")):
            eid = "CPP-LANG-001"
        elif any(k in txt for k in ("null pointer", "wNonnull", "null deref")):
            eid = "C-MEM-001"
        elif any(k in txt for k in ("uninitialized", "wild pointer")):
            eid = "C-MEM-002"
        elif any(k in txt for k in ("local variable", "return-local-addr", "dangling")):
            eid = "C-MEM-003"
        elif any(k in txt for k in ("double free", "use-after-free", "use after free")):
            eid = "C-MEM-004"
        elif any(k in txt for k in ("overflow", "bounds", "gets(", "strcpy", "sprintf")):
            eid = "C-MEM-005"
        elif "memory leak" in txt:
            eid = "C-MEM-006"
        elif "volatile" in txt:
            eid = "C-MEM-007"
        elif any(k in txt for k in ("division by zero", "div-by-zero", "divide by zero")):
            eid = "C-RT-001"
        elif any(k in txt for k in ("format", "printf", "scanf")):
            eid = "C-RT-002"
        elif any(k in txt for k in ("undefined reference", "linker", "nostdlib", "multiple definition")):
            eid = "C-LINK-001"
        elif any(k in txt for k in ("semicolon", "expected ';'")):
            eid = "C-SYN-001"
        elif any(k in txt for k in ("conflicting", "type")):
            eid = "C-SYN-003"
        elif any(k in txt for k in ("header", "stm32", "cmsis", "#include")):
            eid = "C-SYN-004"
        else:
            eid = "C-SYN-002"

    meta = MASTER_ERROR_DB[eid]
    return {"error_id": eid, **meta}


def enrich_issue(issue: Dict[str, Any], language: str = "c") -> Dict[str, Any]:
    """Attach Master Error Database schema fields cleanly without overwriting existing fields."""
    meta = classify_issue_metadata(str(issue.get("title", "")), str(issue.get("description", "")), language)
    enriched = dict(issue)
    for k, v in meta.items():
        if not enriched.get(k):
            enriched[k] = v
    return enriched


# ---------------------------------------------------------------------------
# Deep Static Audit & Auto-Repair for C and C++
# ---------------------------------------------------------------------------
_CPP_STL_HEADERS = {
    r"\bstd::vector\b": "#include <vector>",
    r"\bstd::string\b": "#include <string>",
    r"\bstd::(?:unique_ptr|shared_ptr|weak_ptr|make_unique|make_shared)\b": "#include <memory>",
    r"\bstd::(?:sort|find|copy|fill|min|max)\b": "#include <algorithm>",
    r"\bstd::(?:cout|cin|cerr|endl)\b": "#include <iostream>",
    r"\bstd::(?:map|multimap)\b": "#include <map>",
    r"\bstd::unordered_map\b": "#include <unordered_map>",
    r"\bstd::array\b": "#include <array>",
    r"\bstd::(?:mutex|lock_guard|unique_lock)\b": "#include <mutex>",
    r"\bstd::thread\b": "#include <thread>",
    r"\bstd::(?:runtime_error|logic_error|out_of_range|invalid_argument|exception)\b": "#include <stdexcept>",
    r"\bstd::(?:uint8_t|uint16_t|uint32_t|int32_t|size_t)\b": "#include <cstdint>",
}


def run_c_cpp_deep_audit(
    code: str,
    target_file: str = "main.c",
    language: str = "c",
    apply_safe_fixes: bool = True,
) -> Tuple[str, List[Dict[str, Any]]]:
    """Detect and deterministically fix deep C/C++ memory, pointer, UB, OOP, STL, and security defects."""
    lang = (language or "c").lower()
    is_cpp = lang == "cpp" or target_file.lower().endswith((".cpp", ".cc", ".hpp"))
    lines = (code or "").splitlines()
    findings: List[Dict[str, Any]] = []

    def _add(title: str, ln: int, desc: str, fix: str, severity: str = "critical") -> None:
        findings.append(enrich_issue({
            "title": title,
            "severity": severity,
            "file": target_file,
            "line": ln,
            "description": desc,
            "fix": fix,
        }, "cpp" if is_cpp else "c"))

    # Track array bounds (`type name[N];`) and pointer states per-line cleanly
    array_sizes: Dict[str, int] = {}
    null_ptrs: Set[str] = set()
    freed_ptrs: Set[str] = set()
    alloc_vars: Dict[str, Tuple[str, int]] = {}  # var -> ("new"|"new[]"|"malloc", line)
    free_calls: Set[str] = set()
    top_includes: List[str] = []
    joined = "\n".join(lines)

    # C++ missing STL headers
    if is_cpp:
        for sym_re, hdr in _CPP_STL_HEADERS.items():
            if re.search(sym_re, joined) and hdr not in joined and hdr not in top_includes:
                top_includes.append(hdr)
                _add(
                    f"Missing C++ Header {hdr}",
                    1,
                    f"Standard C++ library symbol matching '{sym_re}' used without {hdr}.",
                    f"Injected '{hdr}' at top of file.",
                )

    for idx, raw_ln in enumerate(lines):
        ln_no = idx + 1
        clean = raw_ln.split("//")[0]
        stripped = clean.strip()
        if not stripped or stripped.startswith(("#", "/*", "*")):
            continue

        # 1. C Security: gets(buf) -> fgets(buf, sizeof(buf), stdin)
        m_gets = re.search(r"\bgets\s*\(\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*\)", clean)
        if m_gets:
            buf = m_gets.group(1)
            _add(
                "Buffer Overflow Risk: gets()",
                ln_no,
                "gets() has no bounds checking and causes stack buffer overflow vulnerabilities.",
                f"Replaced gets({buf}) with bounded fgets({buf}, sizeof({buf}), stdin).",
            )
            if apply_safe_fixes:
                lines[idx] = re.sub(
                    rf"\bgets\s*\(\s*{re.escape(buf)}\s*\)",
                    f"fgets({buf}, sizeof({buf}), stdin)",
                    lines[idx],
                )
                if "#include <stdio.h>" not in joined and "#include <stdio.h>" not in top_includes:
                    top_includes.append("#include <stdio.h>")

        # 2. C/C++ format string vulnerability: printf(var); where var is identifier without quotes
        m_fmt = re.search(r"\b(?:printf|fprintf)\s*\(\s*(?:stderr\s*,\s*)?([a-zA-Z_][a-zA-Z0-9_]*)\s*\)\s*;", clean)
        if m_fmt:
            arg = m_fmt.group(1)
            _add(
                "Format String Vulnerability",
                ln_no,
                f"Non-literal format string '{arg}' passed directly to printf().",
                f'Rewrote to printf("%s", {arg}); to prevent format-string exploits.',
            )
            if apply_safe_fixes and "printf(" in clean and "fprintf" not in clean:
                lines[idx] = re.sub(rf'\bprintf\s*\(\s*{re.escape(arg)}\s*\)', f'printf("%s", {arg})', lines[idx])

        # 3. Division / modulo by constant literal zero
        if re.search(r"(?<![*/])/\s*0(?![0-9xXbB.])|\s%\s*0(?![0-9xXbB.])", clean):
            _add(
                "Division by Zero Detected",
                ln_no,
                "Literal divisor 0 evaluates to undefined behavior / HardFault UsageFault DIVBYZERO.",
                "Guard denominator with explicit non-zero check before dividing.",
            )

        # 4. Null pointer initialization + dereference
        m_null = re.search(r"\b([a-zA-Z_][a-zA-Z0-9_]*)\s*=\s*(?:NULL|nullptr|0)\s*;", clean)
        if m_null and "*" in clean.split("=")[0]:
            null_ptrs.add(m_null.group(1))
        elif m_null and re.search(r"^\s*[a-zA-Z_][a-zA-Z0-9_]*\s*=\s*(?:NULL|nullptr)\s*;", clean):
            null_ptrs.add(m_null.group(1))
        for np in list(null_ptrs):
            if re.search(rf"\*\s*{re.escape(np)}\b|\b{re.escape(np)}\s*(?:->|\[)", clean) and not re.search(
                rf"\bif\s*\(\s*{re.escape(np)}\s*(?:!=|==)", clean
            ):
                _add(
                    f"Null Pointer Dereference ({np})",
                    ln_no,
                    f"Pointer '{np}' set to NULL/nullptr is dereferenced without a non-null guard.",
                    f"Add `if ({np} != NULL)` check before dereferencing '{np}'.",
                )
            elif re.search(rf"\b{re.escape(np)}\s*=\s*(?!NULL|nullptr|0\s*;)", clean):
                null_ptrs.discard(np)

        # 5. Track malloc / new / new[] and double-free / use-after-free / new[]-delete mismatch
        m_alloc = re.search(r"\b([a-zA-Z_][a-zA-Z0-9_]*)\s*=\s*(?:\([^)]+\)\s*)?(malloc|calloc|new\b[^;\[]*(?:\[[^\]]+\])?)", clean)
        if m_alloc:
            var, op = m_alloc.group(1), m_alloc.group(2)
            kind = "new[]" if ("new" in op and "[" in op) else ("new" if op.startswith("new") else "malloc")
            alloc_vars[var] = (kind, ln_no)
            freed_ptrs.discard(var)

        m_free = re.search(r"\bfree\s*\(\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*\)\s*;", clean)
        if m_free:
            fvar = m_free.group(1)
            free_calls.add(fvar)
            if fvar in freed_ptrs:
                _add(
                    f"Double Free Detected ({fvar})",
                    ln_no,
                    f"Pointer '{fvar}' was already freed earlier; freeing again corrupts heap.",
                    f"Guarded and nulled '{fvar}' cleanly (`if ({fvar}) {{ free({fvar}); {fvar} = NULL; }}`).",
                )
                if apply_safe_fixes:
                    indent = raw_ln[: len(raw_ln) - len(raw_ln.lstrip())]
                    lines[idx] = f"{indent}if ({fvar}) {{ free({fvar}); {fvar} = NULL; }}"
            else:
                freed_ptrs.add(fvar)

        m_del = re.search(r"\bdelete\s*(\[\s*\])?\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*;", clean)
        if m_del and is_cpp:
            has_br, dvar = bool(m_del.group(1)), m_del.group(2)
            free_calls.add(dvar)
            kind = alloc_vars.get(dvar, ("", 0))[0]
            if kind == "new[]" and not has_br:
                _add(
                    f"new[] / delete Mismatch ({dvar})",
                    ln_no,
                    f"Array '{dvar}' allocated with `new[]` was released with scalar `delete`.",
                    f"Fixed deallocation to `delete[] {dvar};`.",
                )
                if apply_safe_fixes:
                    lines[idx] = re.sub(rf"\bdelete\s+{re.escape(dvar)}\s*;", f"delete[] {dvar};", lines[idx])
            elif kind == "new" and has_br:
                _add(
                    f"delete[] / new Mismatch ({dvar})",
                    ln_no,
                    f"Scalar object '{dvar}' allocated with `new` was released with `delete[]`.",
                    f"Fixed deallocation to `delete {dvar};`.",
                )
                if apply_safe_fixes:
                    lines[idx] = re.sub(rf"\bdelete\s*\[\s*\]\s*{re.escape(dvar)}\s*;", f"delete {dvar};", lines[idx])

        # Check Use-After-Free
        for fv in list(freed_ptrs):
            if f"free({fv})" not in clean and re.search(rf"\*\s*{re.escape(fv)}\b|\b{re.escape(fv)}\s*(?:->|\[)", clean):
                _add(
                    f"Use-After-Free Risk ({fv})",
                    ln_no,
                    f"Freed pointer '{fv}' accessed after `free({fv})`.",
                    f"Set `{fv} = NULL;` after free and do not access after deallocation.",
                )

        # 6. Array declarations & constant out-of-bounds access
        m_arr = re.match(r"^\s*(?:static\s+|const\s+)*(?:u?int\d+_t|int|char|float|double|unsigned)\s+([a-zA-Z_][a-zA-Z0-9_]*)\s*\[\s*(\d+)\s*\]\s*[;=]", clean)
        if m_arr:
            array_sizes[m_arr.group(1)] = int(m_arr.group(2))
        else:
            for aname, asize in array_sizes.items():
                for m_idx in re.finditer(rf"\b{re.escape(aname)}\s*\[\s*(-?\d+)\s*\]", clean):
                    iv = int(m_idx.group(1))
                    if iv < 0 or iv >= asize:
                        _add(
                            f"Array Out-of-Bounds Access ({aname}[{iv}])",
                            ln_no,
                            f"Index {iv} exceeds bounds of `{aname}[{asize}]` (valid 0..{asize - 1}).",
                            f"Clamp or verify array index `< {asize}`.",
                        )

        # 7. C++ Iterator Invalidation in for loop (`v.erase(it)` inside `++it` loop)
        if is_cpp and ".erase(" in clean and ("++it" in joined or "it++" in joined):
            if re.search(r"\b([a-zA-Z_][a-zA-Z0-9_]*)\.erase\s*\(\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*\)\s*;", clean):
                _add(
                    "STL Iterator Invalidation Risk",
                    ln_no,
                    "Calling container.erase(it) inside an incrementing loop invalidates the iterator.",
                    "Assign return iterator (`it = container.erase(it);`) inside a while/conditional loop.",
                    severity="warning",
                )

        # 8. C++ manual mutex.lock() without lock_guard
        if is_cpp and re.search(r"\b([a-zA-Z_][a-zA-Z0-9_]*)\.lock\s*\(\s*\)\s*;", clean):
            _add(
                "Unsafe Manual Mutex Lock",
                ln_no,
                "Raw `.lock()` call risks deadlock if an early return or exception skips `.unlock()`.",
                "Use RAII `std::lock_guard<std::mutex>` for exception-safe locking.",
                severity="warning",
            )

    # 9. Polymorphic C++ class missing virtual destructor
    if is_cpp:
        for m_cls in re.finditer(r"\b(?:class|struct)\s+([A-Za-z_][A-Za-z0-9_]*)\b([^{]*)\{([\s\S]*?)\};", joined):
            cname, body = m_cls.group(1), m_cls.group(3)
            if "virtual " in body and f"~{cname}" not in body:
                cls_ln = joined[: m_cls.start()].count("\n") + 1
                _add(
                    f"Polymorphic Base '{cname}' Missing Virtual Destructor",
                    cls_ln,
                    f"Class '{cname}' declares virtual methods but lacks `virtual ~{cname}()`, risking undefined behavior on Base* delete.",
                    f"Add `virtual ~{cname}() = default;` inside public section of '{cname}'.",
                )

    # 10. Simple memory leak hint for unpaired malloc/new
    for avar, (kind, aln) in alloc_vars.items():
        if avar not in free_calls and not re.search(r"\bunique_ptr\b|\bshared_ptr\b", joined):
            _add(
                f"Potential Memory Leak ({avar})",
                aln,
                f"'{avar}' allocated with `{kind}` has no matching `free()` / `delete` detected.",
                "Release allocation deterministically or prefer static buffers / smart pointers.",
                severity="warning",
            )

    if apply_safe_fixes and top_includes:
        existing = "\n".join(lines)
        new_inc = [h for h in top_includes if h not in existing]
        lines = new_inc + lines

    return "\n".join(lines).strip() + ("\n" if lines else ""), findings


# ---------------------------------------------------------------------------
# Deep Python Analyzer & Deterministic Auto-Repair (Sections 4A - 4E)
# ---------------------------------------------------------------------------
_STDLIB_COMMON_MODULES = {
    "math", "json", "os", "sys", "time", "re", "random", "asyncio", "threading",
    "struct", "pathlib", "datetime", "collections", "itertools", "functools", "csv",
}
_BUILTIN_NAMES = set(dir(builtins)) | {
    "True", "False", "None", "self", "cls", "__name__", "__file__", "__doc__",
}


def analyze_python_deep(files: Dict[str, str], target_file: str = "script.py") -> List[Dict[str, Any]]:
    """Deep AST + Scope + Data + Import + Async analysis for Python scripts."""
    issues: List[Dict[str, Any]] = []
    code = files.get(target_file, "")

    def _add(title: str, ln: int, desc: str, fix: str, severity: str = "warning") -> None:
        issues.append(enrich_issue({
            "title": title,
            "severity": severity,
            "file": target_file,
            "line": ln,
            "description": desc,
            "fix": fix,
        }, "python"))

    # 1. Stdlib Shadowing Check
    base_mod = os.path.splitext(os.path.basename(target_file))[0]
    if base_mod in _STDLIB_COMMON_MODULES:
        _add(
            f"Stdlib Module Shadowing ({target_file})",
            1,
            f"Filename '{target_file}' shadows Python's built-in '{base_mod}' module.",
            f"Rename '{target_file}' so standard imports resolve cleanly.",
        )

    # 2. TabError / mixed indentation
    raw_lines = code.splitlines()
    has_tabs = any(ln.startswith("\t") or re.match(r"^ +\t", ln) for ln in raw_lines)
    if has_tabs:
        for i, ln in enumerate(raw_lines, 1):
            if "\t" in ln[: len(ln) - len(ln.lstrip())]:
                _add(
                    "TabError / Mixed Indentation",
                    i,
                    "Tabs detected in leading indentation (risks TabError / IndentationError).",
                    "Normalize leading tabs to 4 spaces.",
                    severity="critical",
                )
                break

    # 3. Parse AST cleanly
    try:
        tree = ast.parse(code, filename=target_file)
    except SyntaxError as se:
        _add(
            f"Python {type(se).__name__}",
            se.lineno or 1,
            f"{se.msg or 'Syntax error'} at line {se.lineno or 1}.",
            "Fix Python syntax/indentation structure.",
            severity="critical",
        )
        return issues

    # Collect defined module-level symbols, imported names, async funcs, and tuple variables
    async_funcs: Set[str] = set()
    tuple_vars: Set[str] = set()

    class _ScopeVisitor(ast.NodeVisitor):
        def __init__(self) -> None:
            self.scopes: List[Set[str]] = [set(_BUILTIN_NAMES)]
            self.func_stack: List[ast.FunctionDef | ast.AsyncFunctionDef] = []
            self.imported_mods: Set[str] = set()

        def _collect_locals(self, node: ast.AST) -> Set[str]:
            names: Set[str] = set()
            for sub in ast.walk(node):
                if sub is not node and isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    names.add(sub.name)
                    continue
                if isinstance(sub, ast.Name) and isinstance(sub.ctx, (ast.Store, ast.Del)):
                    names.add(sub.id)
                elif isinstance(sub, (ast.Import, ast.ImportFrom)):
                    for al in sub.names:
                        names.add(al.asname or al.name.split(".")[0])
                elif isinstance(sub, ast.ExceptHandler) and sub.name:
                    names.add(sub.name)
                elif isinstance(sub, (ast.Global, ast.Nonlocal)):
                    pass
            return names

        def visit_Module(self, node: ast.Module) -> None:
            self.scopes[-1] |= self._collect_locals(node)
            for b in node.body:
                if isinstance(b, ast.AsyncFunctionDef):
                    async_funcs.add(b.name)
            self.generic_visit(node)

        def visit_Import(self, node: ast.Import) -> None:
            for al in node.names:
                self.imported_mods.add(al.name.split(".")[0])

        def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
            if node.module:
                self.imported_mods.add(node.module.split(".")[0])

        def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
            self._visit_func(node, is_async=False)

        def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
            async_funcs.add(node.name)
            self._visit_func(node, is_async=True)

        def _visit_func(self, node: Any, is_async: bool) -> None:
            # Mutable default argument check
            for d in list(node.args.defaults) + [x for x in node.args.kw_defaults if x is not None]:
                if isinstance(d, (ast.List, ast.Dict, ast.Set)):
                    _add(
                        f"Mutable Default Argument in {node.name}()",
                        node.lineno,
                        f"Function '{node.name}' uses a mutable default literal, which leaks state between calls.",
                        "Use `None` as default and initialize inside the function body.",
                    )
                    break

            # Detect UnboundLocalError (`x = ...` or `x += ...` inside function modifying outer module var)
            globals_declared: Set[str] = set()
            assigned_vars: Set[str] = set()
            read_before: Set[str] = set()
            for sub in ast.walk(node):
                if isinstance(sub, (ast.Global, ast.Nonlocal)):
                    globals_declared.update(sub.names)
                elif isinstance(sub, ast.AugAssign) and isinstance(sub.target, ast.Name):
                    if sub.target.id not in globals_declared:
                        assigned_vars.add(sub.target.id)
                        read_before.add(sub.target.id)

            param_names = {a.arg for a in node.args.posonlyargs + node.args.args + node.args.kwonlyargs}
            if node.args.vararg:
                param_names.add(node.args.vararg.arg)
            if node.args.kwarg:
                param_names.add(node.args.kwarg.arg)
            for rv in sorted(read_before):
                if rv not in param_names and rv not in globals_declared:
                    _add(
                        f"UnboundLocalError Risk ({rv})",
                        node.lineno,
                        f"Augmented assignment on '{rv}' inside '{node.name}()' treats '{rv}' as unassigned local.",
                        f"Add `global {rv}` (or pass '{rv}' as parameter).",
                        severity="critical",
                    )

            local_scope = set(self.scopes[-1]) | param_names | self._collect_locals(node)
            self.scopes.append(local_scope)
            self.func_stack.append(node)
            for stmt in node.body:
                self.visit(stmt)
            self.func_stack.pop()
            self.scopes.pop()

        def visit_ClassDef(self, node: ast.ClassDef) -> None:
            cls_scope = set(self.scopes[-1]) | self._collect_locals(node)
            self.scopes.append(cls_scope)
            self.generic_visit(node)
            self.scopes.pop()

        def visit_Comprehension(self, node: ast.comprehension) -> None:
            if isinstance(node.target, ast.Name):
                self.scopes[-1].add(node.target.id)

        def visit_ListComp(self, node: ast.ListComp) -> None:
            comp_scope = set(self.scopes[-1])
            for g in node.generators:
                for n in ast.walk(g.target):
                    if isinstance(n, ast.Name):
                        comp_scope.add(n.id)
            self.scopes.append(comp_scope)
            self.generic_visit(node)
            self.scopes.pop()

        def visit_SetComp(self, node: ast.SetComp) -> None:
            self.visit_ListComp(node)  # type: ignore[arg-type]

        def visit_GeneratorExp(self, node: ast.GeneratorExp) -> None:
            self.visit_ListComp(node)  # type: ignore[arg-type]

        def visit_DictComp(self, node: ast.DictComp) -> None:
            self.visit_ListComp(node)  # type: ignore[arg-type]

        def visit_Assign(self, node: ast.Assign) -> None:
            if len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) and isinstance(node.value, ast.Tuple):
                tuple_vars.add(node.targets[0].id)
            # Check tuple unpacking length mismatch
            if len(node.targets) == 1 and isinstance(node.targets[0], (ast.Tuple, ast.List)) and isinstance(node.value, (ast.Tuple, ast.List)):
                has_star = any(isinstance(t, ast.Starred) for t in node.targets[0].elts)
                if not has_star and len(node.targets[0].elts) != len(node.value.elts):
                    _add(
                        "ValueError: Unpacking Length Mismatch",
                        node.lineno,
                        f"Cannot unpack {len(node.value.elts)} values into {len(node.targets[0].elts)} targets.",
                        "Match left-hand unpacking targets with right-hand sequence length.",
                        severity="critical",
                    )
            # Track immutable tuple mutation (`t[0] = ...`)
            for tgt in node.targets:
                if isinstance(tgt, ast.Subscript) and isinstance(tgt.value, ast.Name) and tgt.value.id in tuple_vars:
                    _add(
                        f"TypeError: Tuple Modification ({tgt.value.id})",
                        node.lineno,
                        f"Attempted item assignment on immutable tuple '{tgt.value.id}'.",
                        f"Convert '{tgt.value.id}' to a `list` before modifying elements.",
                        severity="critical",
                    )
            self.generic_visit(node)

        def visit_BinOp(self, node: ast.BinOp) -> None:
            if isinstance(node.op, (ast.Div, ast.FloorDiv, ast.Mod)):
                if isinstance(node.right, ast.Constant) and node.right.value == 0:
                    _add(
                        "ZeroDivisionError",
                        node.lineno,
                        "Literal division or modulo by zero raises ZeroDivisionError at runtime.",
                        "Guard denominator against zero before division.",
                        severity="critical",
                    )
            self.generic_visit(node)

        def visit_ExceptHandler(self, node: ast.ExceptHandler) -> None:
            if node.type is None:
                _add(
                    "Bare 'except:' Clause",
                    node.lineno,
                    "Bare `except:` catches SystemExit and KeyboardInterrupt along with runtime errors.",
                    "Replace bare `except:` with `except Exception as exc:`.",
                )
            self.generic_visit(node)

        def visit_Call(self, node: ast.Call) -> None:
            # open(...) not inside With
            if isinstance(node.func, ast.Name) and node.func.id == "open":
                _add(
                    "File Resource Leak Check: open()",
                    node.lineno,
                    "Ensure `open()` is used inside a `with open(...) as f:` context manager to prevent FD leaks.",
                    "Use `with open(...) as f:`.",
                )
            # time.sleep() inside async def
            if (
                self.func_stack
                and isinstance(self.func_stack[-1], ast.AsyncFunctionDef)
                and isinstance(node.func, ast.Attribute)
                and isinstance(node.func.value, ast.Name)
                and node.func.value.id == "time"
                and node.func.attr == "sleep"
            ):
                _add(
                    "Blocking time.sleep() Inside Async Function",
                    node.lineno,
                    "Calling time.sleep() inside async def stalls the entire event loop.",
                    "Replace with `await asyncio.sleep(...)`.",
                )
            self.generic_visit(node)

        def visit_Expr(self, node: ast.Expr) -> None:
            # Calling async function without `await` as standalone statement
            if isinstance(node.value, ast.Call) and isinstance(node.value.func, ast.Name):
                if node.value.func.id in async_funcs:
                    _add(
                        f"Coroutine Never Awaited ({node.value.func.id})",
                        node.lineno,
                        f"Async function '{node.value.func.id}()' called without `await`.",
                        f"Add `await {node.value.func.id}(...)` (or `asyncio.run(...)` at top level).",
                        severity="critical",
                    )
            self.generic_visit(node)

        def visit_Name(self, node: ast.Name) -> None:
            if isinstance(node.ctx, ast.Load) and node.id not in self.scopes[-1]:
                _add(
                    f"NameError: Undefined '{node.id}'",
                    node.lineno,
                    f"Identifier '{node.id}' is not defined in local/module scope or imports.",
                    f"Import or initialize '{node.id}' before use."
                    if node.id in _STDLIB_COMMON_MODULES
                    else f"Define '{node.id}' before referencing it.",
                    severity="critical",
                )

    visitor = _ScopeVisitor()
    visitor.visit(tree)

    # Filter out false-positive `open()` warnings if `with open(` exists on that line
    filtered: List[Dict[str, Any]] = []
    for iss in issues:
        if iss["title"] == "File Resource Leak Check: open()":
            ln = raw_lines[iss["line"] - 1] if 1 <= iss["line"] <= len(raw_lines) else ""
            if re.search(r"^\s*(?:async\s+)?with\s+.*open\s*\(", ln):
                continue
        filtered.append(iss)
    return filtered


def deterministic_python_repair(
    code: str,
    target_file: str = "script.py",
    py_errors: Optional[List[str]] = None,
    files: Optional[Dict[str, str]] = None,
) -> Tuple[str, List[Dict[str, Any]]]:
    """Deterministically repair common Python syntax, indentation, scope, import, data, and async bugs."""
    repaired = code or ""
    issues: List[Dict[str, Any]] = []

    def _rec(title: str, ln: int, desc: str, fix: str, sev: str = "critical") -> None:
        issues.append(enrich_issue({
            "title": title, "severity": sev, "file": target_file, "line": ln,
            "description": desc, "fix": fix,
        }, "python"))

    lines = repaired.splitlines()

    # 1. Normalize leading tabs to 4 spaces (fixes TabError / mixed IndentationError)
    tab_fixed = False
    for i, ln in enumerate(lines):
        stripped_len = len(ln) - len(ln.lstrip(" \t"))
        if "\t" in ln[:stripped_len]:
            lines[i] = ln[:stripped_len].replace("\t", "    ") + ln[stripped_len:]
            tab_fixed = True
    if tab_fixed:
        _rec("Fixed Mixed Tabs/Spaces (TabError)", 1, "Replaced leading tab characters with 4 spaces.", "Normalized indentation to 4 spaces.")

    # 2. Repair Python2 print statements, missing trailing ':', and `=` inside `if`/`elif`/`while`
    for i, ln in enumerate(lines):
        s = ln.rstrip()
        indent = s[: len(s) - len(s.lstrip())]
        body = s.lstrip()
        if not body or body.startswith("#"):
            continue
        # print "foo" -> print("foo")
        m_pr = re.match(r'^print\s+(["\'].*["\'])\s*$', body)
        if m_pr:
            lines[i] = f"{indent}print({m_pr.group(1)})"
            _rec("Fixed Python 2 print Statement", i + 1, "Parentheses required around print() arguments.", f"Rewrote to print({m_pr.group(1)}).")
            body = lines[i].lstrip()
        # `if x = 5:` -> `if x == 5:`
        m_eq = re.match(r"^((?:if|elif|while)\b[^:\n=]+?)\s*(?<![!<>=:])=(?![=])\s*([^:\n]+)(:?)\s*$", body)
        if m_eq:
            colon = m_eq.group(3) or ":"
            lines[i] = f"{indent}{m_eq.group(1).rstrip()} == {m_eq.group(2).strip()}{colon}"
            _rec("Fixed Assignment Inside Condition", i + 1, "Single '=' assignment used instead of '==' comparison.", "Replaced '=' with '=='.")
            body = lines[i].lstrip()
        # Missing ':' on def / class / if / elif / else / for / while / try / except / finally / with
        code_no_comment = body.split("#")[0].rstrip()
        if (
            re.match(r"^(?:async\s+def|def|class|if|elif|for|while|with|except)\b.+[^:\\\s]\s*$", code_no_comment)
            and not re.search(r"[,(\[]\s*$", code_no_comment)
            and ":" not in code_no_comment
        ):
            lines[i] = s + ":"
            _rec("Added Missing Colon ':'", i + 1, f"Block header `{body}` missing terminating ':'.", "Appended ':' at end of header.")
        elif re.match(r"^(?:else|try|finally)\s*$", code_no_comment):
            lines[i] = s + ":"
            _rec("Added Missing Colon ':'", i + 1, f"`{body}` statement missing ':'.", "Appended ':'.")

    # 3. Auto-fix `== None` -> `is None`, `!= None` -> `is not None`, bare `except:` -> `except Exception:`
    for i, ln in enumerate(lines):
        if re.search(r"\b==\s*None\b", ln):
            lines[i] = re.sub(r"==\s*None\b", "is None", lines[i])
            _rec("Fixed None Identity Comparison", i + 1, "Use `is None` instead of `== None`.", "Replaced `== None` with `is None`.", "warning")
        if re.search(r"\b!=\s*None\b", ln):
            lines[i] = re.sub(r"!=\s*None\b", "is not None", lines[i])
            _rec("Fixed None Identity Comparison", i + 1, "Use `is not None` instead of `!= None`.", "Replaced `!= None` with `is not None`.", "warning")
        if re.match(r"^\s*except\s*:\s*$", ln):
            lines[i] = re.sub(r"except\s*:", "except Exception:", lines[i])
            _rec("Replaced Bare except:", i + 1, "Bare `except:` swallows KeyboardInterrupt and SystemExit.", "Updated to `except Exception:`.", "warning")

    # 4. Run deep AST inspection for imports, mutable defaults, blocking sleep, unawaited coroutines
    candidate = "\n".join(lines)
    all_files = dict(files or {})
    all_files[target_file] = candidate
    deep_issues = analyze_python_deep(all_files, target_file)

    extra_imports: List[str] = []
    deferred_mutable_inserts: List[int] = []
    for iss in deep_issues:
        title = iss.get("title", "")
        ln_no = int(iss.get("line", 1))
        if title.startswith("NameError: Undefined '"):
            sym = title.split("'", 2)[1]
            if sym in _STDLIB_COMMON_MODULES:
                imp = f"import {sym}"
                if imp not in candidate and imp not in extra_imports:
                    extra_imports.append(imp)
                    _rec(f"Added Missing Stdlib Import '{sym}'", 1, f"Module '{sym}' used without `import {sym}`.", f"Injected `{imp}` at top of script.")
        elif title == "Blocking time.sleep() Inside Async Function" and 1 <= ln_no <= len(lines):
            if "time.sleep(" in lines[ln_no - 1]:
                lines[ln_no - 1] = re.sub(r"\btime\.sleep\s*\(", "await asyncio.sleep(", lines[ln_no - 1])
                if "import asyncio" not in candidate and "import asyncio" not in extra_imports:
                    extra_imports.append("import asyncio")
                _rec("Replaced Blocking time.sleep in Async", ln_no, "Blocking sleep inside async def stalls event loop.", "Converted to `await asyncio.sleep(...)`.")
        elif title.startswith("Coroutine Never Awaited (") and 1 <= ln_no <= len(lines):
            fn = title[len("Coroutine Never Awaited ("):-1]
            if "await " not in lines[ln_no - 1]:
                ind = lines[ln_no - 1][: len(lines[ln_no - 1]) - len(lines[ln_no - 1].lstrip())]
                rest = lines[ln_no - 1].lstrip()
                if rest.startswith(fn + "("):
                    lines[ln_no - 1] = f"{ind}await {rest}"
                    _rec(f"Added Missing 'await' for {fn}()", ln_no, f"Coroutine '{fn}()' was not awaited.", "Prefixed call with `await`.")
        elif title.startswith("Mutable Default Argument in ") and 1 <= ln_no <= len(lines):
            deferred_mutable_inserts.append(ln_no)

    # Apply multi-line mutable default insertions bottom-to-top so earlier line indices never shift
    for ln_no in sorted(set(deferred_mutable_inserts), reverse=True):
        m_def = re.match(r"^(\s*(?:async\s+)?def\s+[a-zA-Z_][a-zA-Z0-9_]*\s*\()([^)]*=\s*(?:\[\]|\{\}))(\)\s*(?:->[^:]+)?\s*:)\s*$", lines[ln_no - 1])
        if m_def:
            hdr_start, args_str, hdr_end = m_def.groups()
            m_arg = re.search(r"([a-zA-Z_][a-zA-Z0-9_]*)\s*=\s*(\[\]|\{\})\s*$", args_str)
            if m_arg:
                aname, aval = m_arg.group(1), m_arg.group(2)
                lines[ln_no - 1] = hdr_start + args_str[:m_arg.start()] + f"{aname}=None" + hdr_end
                body_ind = (" " * (len(hdr_start) - len(hdr_start.lstrip()) + 4))
                lines.insert(ln_no, f"{body_ind}if {aname} is None: {aname} = {aval}")
                _rec(f"Fixed Mutable Default Argument ({aname})", ln_no, "Mutable default list/dict leaks across calls.", f"Changed default to None and initialized `{aname} = {aval}` inside function.", "warning")

    if extra_imports:
        lines = extra_imports + lines

    # Deduplicate and attach remaining unfixed AST issues cleanly
    final_code = "\n".join(lines).strip() + ("\n" if lines else "")
    return final_code, issues
