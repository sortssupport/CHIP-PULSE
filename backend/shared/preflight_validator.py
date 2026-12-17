"""Pre-Flight Static Hardware Validator for C/C++ Firmware before Compilation/Flashing.

Checks real embedded hardware hazards without mocking:
1. Missing RCC peripheral clock gating before accessing GPIO/USART/SPI/I2C/ADC/TIM/CAN
2. Accidental SWD debug pin lockout (PA13/PA14 overwrite or AFIO_MAPR SWJ disable)
3. Hardcoded USART_BRR clock math mismatch against MCU core clock frequency
4. Non-volatile MMIO pointer casts that optimizers can elide
5. Intra-project GPIO CRL/CRH/MODER/AFR & shared-IP pinmux collisions (e.g. USART3/I2C2, SPI1/DAC, CAN/USB)
6. Custom uploaded CMSIS-SVD MMIO address & read-only register validation
"""
import re
from typing import Any, Dict, List, Set, Tuple

try:
    from . import cmsis_pack_loader
    from . import pinmux_scheduler
except ImportError:
    import cmsis_pack_loader  # type: ignore
    import pinmux_scheduler  # type: ignore


_PERIPHERAL_RCC_RULES = [
    ("GPIOA", r"\bGPIOA(?:->|_)", r"RCC_(?:AHB1ENR|APB2ENR|AHB2ENR|IOPENR)|GPIOAEN|IOPAEN|(?:1U?\s*<<\s*2\b)"),
    ("GPIOB", r"\bGPIOB(?:->|_)", r"RCC_(?:AHB1ENR|APB2ENR|AHB2ENR|IOPENR)|GPIOBEN|IOPBEN|(?:1U?\s*<<\s*3\b)"),
    ("GPIOC", r"\bGPIOC(?:->|_)", r"RCC_(?:AHB1ENR|APB2ENR|AHB2ENR|IOPENR)|GPIOCEN|IOPCEN|(?:1U?\s*<<\s*4\b)"),
    ("GPIOD", r"\bGPIOD(?:->|_)", r"RCC_(?:AHB1ENR|APB2ENR|AHB2ENR|IOPENR)|GPIODEN|IOPDEN|(?:1U?\s*<<\s*5\b)"),
    ("AFIO", r"\bAFIO(?:->|_)", r"AFIOEN|RCC_APB2ENR.*<<\s*0\b"),
    ("USART1", r"\bUSART1(?:->|_)", r"USART1EN|RCC_APB2ENR_USART1EN|1U?\s*<<\s*14\b"),
    ("USART2", r"\bUSART2(?:->|_)", r"USART2EN|RCC_APB1ENR_USART2EN|1U?\s*<<\s*17\b"),
    ("USART3", r"\bUSART3(?:->|_)", r"USART3EN|RCC_APB1ENR_USART3EN|1U?\s*<<\s*18\b"),
    ("SPI1", r"\bSPI1(?:->|_)", r"SPI1EN|RCC_APB2ENR_SPI1EN|1U?\s*<<\s*12\b"),
    ("SPI2", r"\bSPI2(?:->|_)", r"SPI2EN|RCC_APB1ENR_SPI2EN|1U?\s*<<\s*14\b"),
    ("I2C1", r"\bI2C1(?:->|_)", r"I2C1EN|RCC_APB1ENR_I2C1EN|1U?\s*<<\s*21\b"),
    ("I2C2", r"\bI2C2(?:->|_)", r"I2C2EN|RCC_APB1ENR_I2C2EN|1U?\s*<<\s*22\b"),
    ("ADC1", r"\bADC1(?:->|_)", r"ADC1EN|RCC_APB2ENR_ADC1EN|1U?\s*<<\s*9\b"),
    ("DAC", r"\bDAC(?:->|_)", r"DACEN|RCC_APB1ENR_DACEN|1U?\s*<<\s*29\b"),
    ("CAN1", r"\bCAN1?(?:->|_)", r"CAN1?EN|RCC_APB1ENR_CAN1?EN|1U?\s*<<\s*25\b"),
    ("TIM2", r"\bTIM2(?:->|_)", r"TIM2EN|RCC_APB1ENR_TIM2EN|1U?\s*<<\s*0\b"),
    ("TIM3", r"\bTIM3(?:->|_)", r"TIM3EN|RCC_APB1ENR_TIM3EN|1U?\s*<<\s*1\b"),
    ("TIM4", r"\bTIM4(?:->|_)", r"TIM4EN|RCC_APB1ENR_TIM4EN|1U?\s*<<\s*2\b"),
]


def run_preflight_checks(
    files: Dict[str, str],
    target_mcu: str = "STM32F103xE",
    freq_mhz: int = 72,
    language: str = "c",
) -> Dict[str, Any]:
    """Run static hardware sanity checks across all project C/C++ files."""
    if str(language).lower() == "python":
        return {
            "passed": True,
            "target_mcu": target_mcu,
            "checks": [{
                "rule": "Python Runtime Check",
                "severity": "info",
                "file": "main.py",
                "line": 1,
                "message": "Bare-metal RCC/SWD pin checks apply to C/C++ firmware; Python syntax validated at build/run time.",
            }],
            "warnings": 0,
            "critical": 0,
        }

    findings: List[Dict[str, Any]] = []
    combined = "\n".join(files.values())

    # 1. RCC Clock Enable Check
    for periph, access_re, rcc_re in _PERIPHERAL_RCC_RULES:
        for fname, content in files.items():
            if not re.search(access_re, content):
                continue
            # Also allow generic RCC_APB2ENR / RCC_AHB1ENR mention if project has it anywhere
            has_rcc = bool(re.search(rcc_re, combined, re.IGNORECASE)) or bool(
                re.search(r"RCC->(?:APB1ENR|APB2ENR|AHB1ENR)\s*\|=", combined)
            )
            if not has_rcc:
                first_line = 1
                for idx, ln in enumerate(content.splitlines(), 1):
                    if re.search(access_re, ln):
                        first_line = idx
                        break
                findings.append({
                    "rule": "RCC Clock Gating",
                    "severity": "critical",
                    "file": fname,
                    "line": first_line,
                    "message": (
                        f"{periph} registers are accessed, but no corresponding RCC clock enable "
                        f"({rcc_re.split('|')[0]}) was detected. Writing peripheral registers with clock gated causes hard faults or silent no-ops."
                    ),
                })

    # 2. SWD Pin Lockout Risk (PA13 SWDIO / PA14 SWCLK)
    for fname, content in files.items():
        lines = content.splitlines()
        for idx, ln in enumerate(lines, 1):
            clean = ln.split("//")[0]
            # STM32F1 AFIO_MAPR SWJ_CFG = 100 disables both JTAG and SWD!
            if re.search(r"AFIO(?:->|_)?MAPR", clean) and re.search(r"0x0?4000000|0x0?7000000|4\s*<<\s*24|7\s*<<\s*24", clean):
                findings.append({
                    "rule": "SWD Debug Pin Lockout",
                    "severity": "critical",
                    "file": fname,
                    "line": idx,
                    "message": "AFIO_MAPR SWJ_CFG disable detected! Disabling SWJ-DP locks PA13/PA14 and bricks ST-Link SWD flashing until BOOT0/NRST hardware reset.",
                })
            # Direct GPIOA CRH overwrite (pins 8..15) or MODER overwrite without preserving PA13/PA14 bits
            if re.search(r"GPIOA(?:->|_)?CRH\s*=", clean) and not re.search(r"\|=|&=", clean):
                findings.append({
                    "rule": "SWD PA13/PA14 Overwrite Risk",
                    "severity": "warning",
                    "file": fname,
                    "line": idx,
                    "message": "Direct assignment 'GPIOA_CRH =' overwrites PA13 (SWDIO) and PA14 (SWCLK) configuration bits [20..27]. Use read-modify-write masking or leave PA13/PA14 untouched.",
                })
            # Explicit bit-shift writes touching PA13 (CRH bit 20 / MODER bit 26) or PA14 (CRH bit 24 / MODER bit 28)
            if re.search(r"GPIOA(?:->|_)?CRH\b.*<<\s*(?:20|24)\b", clean) or re.search(
                r"GPIOA(?:->|_)?MODER\b.*<<\s*(?:26|28|13\s*\*\s*2|14\s*\*\s*2)\b", clean
            ):
                findings.append({
                    "rule": "SWD Debug Pin Lockout",
                    "severity": "critical",
                    "file": fname,
                    "line": idx,
                    "message": "GPIOA configuration shift modifies PA13 (SWDIO) or PA14 (SWCLK), risking immediate SWD probe disconnect.",
                })

    # 3. Hardcoded USART_BRR check against MCU HSI / System Clock
    # Note: bare-metal STM32F1 resets to 8MHz HSI unless PLL initialized, STM32F4 to 16MHz HSI unless PLL set
    hsi_default_hz = 16_000_000 if ("F4" in target_mcu.upper() or "H7" in target_mcu.upper()) else 8_000_000
    uses_pll = bool(re.search(r"RCC_CFGR|PLLM|PLLN|SystemCoreClock", combined))
    active_pclk_hz = (freq_mhz * 1_000_000) if uses_pll else hsi_default_hz

    for fname, content in files.items():
        for idx, ln in enumerate(content.splitlines(), 1):
            m_brr = re.search(r"USART\d?(?:->|_)?BRR\s*=\s*(0x[0-9A-Fa-f]+|\d+)", ln)
            if m_brr:
                raw_brr = int(m_brr.group(1), 0)
                if raw_brr > 0:
                    est_baud = round(active_pclk_hz / raw_brr)
                    findings.append({
                        "rule": "USART_BRR Baud Math",
                        "severity": "info" if (9000 <= est_baud <= 120000 or 110000 <= est_baud <= 120000) else "warning",
                        "file": fname,
                        "line": idx,
                        "message": (
                            f"USART_BRR={m_brr.group(1)} ({raw_brr}) @ {active_pclk_hz // 1_000_000}MHz "
                            f"{'PLL' if uses_pll else 'HSI reset clock'} yields ~{est_baud} baud. Verify peripheral clock matches host terminal."
                        ),
                    })

    # 4. Non-volatile MMIO pointer check
    for fname, content in files.items():
        for idx, ln in enumerate(content.splitlines(), 1):
            if re.search(r"\(\*\s*\(\s*(?:uint32_t|int32_t|uint16_t)\s*\*\s*\)\s*0x[0-9a-fA-F]+\s*\)", ln):
                findings.append({
                    "rule": "Missing volatile on MMIO",
                    "severity": "critical",
                    "file": fname,
                    "line": idx,
                    "message": "Memory-mapped register pointer lacks 'volatile'. Compiler optimization (-O2/-Os) will cache or remove bus writes.",
                })

    # 5. Intra-Project GPIO / Alternate-Function Pinmux Collision Audit
    pin_writes: Dict[str, List[Tuple[str, int, str]]] = {}
    detected_ips: Set[str] = set()
    ip_first_loc: Dict[str, Tuple[str, int]] = {}

    _PIN_IP_PATTERNS = [
        ("USART1", r"\bUSART1(?:->|_)"),
        ("USART2", r"\bUSART2(?:->|_)"),
        ("USART3", r"\bUSART3(?:->|_)"),
        ("SPI1", r"\bSPI1(?:->|_)"),
        ("SPI2", r"\bSPI2(?:->|_)"),
        ("I2C1", r"\bI2C1(?:->|_)"),
        ("I2C2", r"\bI2C2(?:->|_)"),
        ("CAN1", r"\bCAN1?(?:->|_)"),
        ("USB", r"\bUSB(?:->|_)"),
        ("DAC", r"\bDAC(?:->|_)"),
        ("ADC", r"\bADC1?(?:->|_)"),
        ("PWM", r"\bTIM[23](?:->|_)"),
    ]

    for fname, content in files.items():
        for idx, ln in enumerate(content.splitlines(), 1):
            clean = ln.split("//")[0]
            # Parse explicit GPIOx CRL/CRH/MODER/AFR nibble shifts: GPIOA->CRL |= (0xB << 8) -> PA2
            for m_crl in re.finditer(r"GPIO([A-E])(?:->|_)?(CRL|CRH)\b[^;\n]*(?:\|=\s*[^;\n]*|\b)(0x[0-9A-Fa-f]+U?|\d+U?)\s*<<\s*(\d+)", clean):
                port, reg, mode_val, shift_s = m_crl.groups()
                shift = int(shift_s)
                if 0 <= shift <= 28:
                    pin_num = (shift // 4) + (8 if reg == "CRH" else 0)
                    pin_id = f"P{port}{pin_num}"
                    pin_writes.setdefault(pin_id, []).append((fname, idx, f"{reg}={mode_val}@{shift}"))

            for m_mod in re.finditer(r"GPIO([A-E])(?:->|_)?(MODER|AFR\[[01]\]|AFRL|AFRH)\b[^;\n]*<<\s*(?:\(?\s*(\d+)\s*\*\s*[24]|(\d+))", clean):
                port = m_mod.group(1)
                reg = m_mod.group(2)
                if m_mod.group(3):
                    pin_idx = int(m_mod.group(3))
                else:
                    sh = int(m_mod.group(4))
                    pin_idx = sh // (2 if "MODER" in reg else 4)
                if "AFRH" in reg or "AFR[1]" in reg:
                    pin_idx += 8
                if 0 <= pin_idx <= 15:
                    pin_id = f"P{port}{pin_idx}"
                    pin_writes.setdefault(pin_id, []).append((fname, idx, reg))

            for ip_name, ip_re in _PIN_IP_PATTERNS:
                if re.search(ip_re, clean):
                    detected_ips.add(ip_name)
                    ip_first_loc.setdefault(ip_name, (fname, idx))

    for pin_id, locs in pin_writes.items():
        distinct_files = {loc[0] for loc in locs}
        distinct_modes = {loc[2] for loc in locs}
        # Skip single-pin RMW read+set sequences in the same mode if consistent; flag multi-file or conflicting modes
        if len(distinct_files) > 1 or (len(distinct_modes) > 1 and not any("AFR" in m for m in distinct_modes)):
            first_f, first_l, _ = locs[0]
            findings.append({
                "rule": "GPIO Pinmux Collision",
                "severity": "warning",
                "file": first_f,
                "line": first_l,
                "message": (
                    f"Physical pin {pin_id} is reconfigured across {', '.join(sorted(distinct_files))} "
                    f"({', '.join(sorted(distinct_modes))}). Ensure deinit/isolation before switching alternate functions."
                ),
            })

    if len(detected_ips) > 1:
        has_deinit_guard = bool(re.search(r"CMD:DEINIT|CMD:MUX|_deinit\s*\(", combined, re.IGNORECASE))
        schedule = pinmux_scheduler.build_pinmux_schedule(sorted(detected_ips), mcu=target_mcu)
        for conflict in schedule.get("conflicts", []):
            owners = conflict.get("owners", [])
            anchor = ip_first_loc.get(owners[0], (next(iter(files.keys()), "main.c"), 1))
            findings.append({
                "rule": "Shared-Pin IP Contention",
                "severity": "info" if has_deinit_guard else "warning",
                "file": anchor[0],
                "line": anchor[1],
                "message": (
                    f"Pin {conflict['pin']} is shared by {' and '.join(owners)} "
                    f"({', '.join(f'{k}={v}' for k, v in conflict['signals'].items())}). "
                    + (
                        "Deinit/mux isolation detected."
                        if has_deinit_guard
                        else "Isolate with peripheral deinit / pinmux phase scheduling before driving both peripherals."
                    )
                ),
            })

    # 6. Custom CMSIS-SVD MMIO Address & Read-Only Register Cross-Check
    custom_spec = cmsis_pack_loader.get_custom_mcu_spec(target_mcu)
    if custom_spec:
        svd_periphs = cmsis_pack_loader.get_custom_svd_peripherals(target_mcu)
        addr_to_reg: Dict[int, Dict[str, Any]] = {}
        for pname, pinfo in svd_periphs.items():
            for reg in pinfo.get("registers", []):
                addr_val = reg.get("address")
                if isinstance(addr_val, int):
                    addr_to_reg[addr_val] = {**reg, "peripheral": pname}

        if addr_to_reg:
            findings.append({
                "rule": "Custom SVD Cross-Check Active",
                "severity": "info",
                "file": next(iter(files.keys()), "main.c"),
                "line": 1,
                "message": f"Cross-checking MMIO addresses against custom SVD '{target_mcu}' ({len(svd_periphs)} peripherals, {len(addr_to_reg)} registers).",
            })
            # Collect #define macro aliases -> MMIO addresses across project headers/sources
            macro_to_addr: Dict[str, int] = {}
            for fname, content in files.items():
                for ln in content.splitlines():
                    clean_ln = ln.split("//")[0]
                    m_def = re.match(
                        r"^\s*#define\s+([A-Za-z_][A-Za-z0-9_]*)\b[^/\n]*(0x4[0-9A-Fa-f]{7}|0x5[0-9A-Fa-f]{7})",
                        clean_ln,
                    )
                    if m_def:
                        macro_to_addr[m_def.group(1)] = int(m_def.group(2), 16)

            for fname, content in files.items():
                for idx, ln in enumerate(content.splitlines(), 1):
                    clean = ln.split("//")[0]
                    for m_addr in re.finditer(r"\*\s*\(\s*volatile\s+(?:uint32_t|uint16_t|uint8_t)\s*\*\s*\)\s*(0x4[0-9A-Fa-f]{7}|0x5[0-9A-Fa-f]{7})", clean):
                        mmio_addr = int(m_addr.group(1), 16)
                        reg_meta = addr_to_reg.get(mmio_addr)
                        if reg_meta is None:
                            findings.append({
                                "rule": "SVD Unknown MMIO Address",
                                "severity": "warning",
                                "file": fname,
                                "line": idx,
                                "message": f"MMIO address 0x{mmio_addr:08X} is not defined in loaded SVD for {target_mcu}.",
                            })
                        else:
                            access = str(reg_meta.get("access", "")).lower()
                            if "read-only" in access and re.search(rf"{re.escape(m_addr.group(1))}\)?\s*[|&~+\-\^]?=(?!=)", clean):
                                findings.append({
                                    "rule": "SVD Read-Only Register Write",
                                    "severity": "critical",
                                    "file": fname,
                                    "line": idx,
                                    "message": f"Write to read-only SVD register {reg_meta['peripheral']}->{reg_meta['name']} (0x{mmio_addr:08X}).",
                                })
                    # Also check writes through #define MMIO register macros on non-#define statements
                    if not clean.lstrip().startswith("#define") and macro_to_addr:
                        for m_assign in re.finditer(r"\b([A-Za-z_][A-Za-z0-9_]*)\b\s*[|&~+\-\^]?=(?!=)", clean):
                            ident = m_assign.group(1)
                            mmio_addr = macro_to_addr.get(ident)
                            if mmio_addr is not None:
                                reg_meta = addr_to_reg.get(mmio_addr)
                                if reg_meta and "read-only" in str(reg_meta.get("access", "")).lower():
                                    findings.append({
                                        "rule": "SVD Read-Only Register Write",
                                        "severity": "critical",
                                        "file": fname,
                                        "line": idx,
                                        "message": f"Write via '{ident}' to read-only SVD register {reg_meta['peripheral']}->{reg_meta['name']} (0x{mmio_addr:08X}).",
                                    })

    # 7. Hardware Lifecycle Safety: ISR Blocking, Infinite Bus Polling, DMA Zero-Count, Watchdog & Flash Unlock
    for fname, content in files.items():
        lines = content.splitlines()
        in_isr = False
        isr_brace_depth = 0
        for idx, raw_ln in enumerate(lines, 1):
            clean = raw_ln.split("//")[0]
            if re.search(r"\b[A-Za-z0-9_]+_IRQHandler\s*\(", clean):
                in_isr = True
                isr_brace_depth = clean.count("{") - clean.count("}")
            elif in_isr:
                isr_brace_depth += clean.count("{") - clean.count("}")
                if re.search(r"\bdelay(?:_ms|_us)?\s*\(|\bwhile\s*\(\s*1\s*\)", clean):
                    findings.append({
                        "rule": "Blocking Wait Inside Interrupt Handler",
                        "severity": "critical",
                        "file": fname,
                        "line": idx,
                        "message": "Blocking delay/while(1) inside *_IRQHandler causes interrupt starvation and misses higher-latency events.",
                    })
                if isr_brace_depth <= 0 and "}" in clean:
                    in_isr = False

            # Unbounded hardware status polling loop without timeout counter (`while (!(SPI1->SR & ...));`)
            if re.search(r"\bwhile\s*\([^)]*(?:SR|ISR|CSR|STAT)\b[^)]*\)\s*;", clean):
                findings.append({
                    "rule": "Unbounded Peripheral Polling Loop",
                    "severity": "warning",
                    "file": fname,
                    "line": idx,
                    "message": "Polling peripheral status flag without timeout guard risks permanent firmware hang on NACK/bus-stuck.",
                })

            # DMA enable without CNDTR/NDTR programming visible in project
            if re.search(r"DMA\d*(?:_Channel\d+|_Stream\d+)?(?:->|_)?CCR\b[^;\n]*\|=[^;\n]*(?:EN\b|<<\s*0\b|\b1\b)", clean):
                if not re.search(r"CNDTR|NDTR", combined):
                    findings.append({
                        "rule": "DMA Enable Without Transfer Count (CNDTR/NDTR)",
                        "severity": "critical",
                        "file": fname,
                        "line": idx,
                        "message": "DMA channel enabled without configuring CNDTR/NDTR transfer count; DMA transfer will not execute.",
                    })

            # Flash program/erase without FLASH_KEYR unlock sequence
            if re.search(r"FLASH(?:->|_)?CR\b[^;\n]*\|=[^;\n]*(?:PG|PER|MER|SER)", clean):
                if not re.search(r"KEYR|0x45670123", combined, re.IGNORECASE):
                    findings.append({
                        "rule": "Flash Write Without Unlock Sequence",
                        "severity": "warning",
                        "file": fname,
                        "line": idx,
                        "message": "FLASH_CR modified without programming FLASH_KEYR unlock keys (0x45670123 / 0xCDEF89AB).",
                    })

    # Independent Watchdog enabled without periodic reload key 0xAAAA
    if re.search(r"IWDG(?:->|_)?KR\b[^;\n]*0xCCCC", combined, re.IGNORECASE) and not re.search(r"0xAAAA", combined, re.IGNORECASE):
        findings.append({
            "rule": "Watchdog Refresh Missing (IWDG)",
            "severity": "warning",
            "file": next(iter(files.keys()), "main.c"),
            "line": 1,
            "message": "Independent Watchdog (IWDG_KR = 0xCCCC) started without reload key 0xAAAA in main loop; MCU will reset periodically.",
        })

    crit = sum(1 for f in findings if f["severity"] == "critical")
    warn = sum(1 for f in findings if f["severity"] == "warning")
    return {
        "passed": crit == 0,
        "target_mcu": target_mcu,
        "clock_assumed_mhz": round(active_pclk_hz / 1_000_000, 1),
        "critical": crit,
        "warnings": warn,
        "checks": findings,
    }

