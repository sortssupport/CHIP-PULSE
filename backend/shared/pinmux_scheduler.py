"""
Dynamic Shared-Pin Conflict Graph & Multiplexer Phase Scheduler.

Resolves hardware pin collisions when multiple peripherals or multiple instances
of the same IP (e.g., USART1/2/3, SPI1/2, I2C1/2, CAN1/USB, DAC/SPI1, PWM/ADC)
must be validated on a physical MCU without electrical contention.

Outputs deterministic, graph-colored test execution phases with explicit
CMD:DEINIT:<INST> -> CMD:MUX:<INST> transition hooks before running agents.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple


# Default STM32F1 / STM32F4 physical pinmux maps
_STM32_INSTANCE_PINS: Dict[str, Dict[str, str]] = {
    "USART1": {"PA9": "USART1_TX", "PA10": "USART1_RX"},
    "USART2": {"PA2": "USART2_TX", "PA3": "USART2_RX"},
    "USART3": {"PB10": "USART3_TX", "PB11": "USART3_RX"},
    "SPI1": {"PA4": "SPI1_NSS", "PA5": "SPI1_SCK", "PA6": "SPI1_MISO", "PA7": "SPI1_MOSI"},
    "SPI2": {"PB12": "SPI2_NSS", "PB13": "SPI2_SCK", "PB14": "SPI2_MISO", "PB15": "SPI2_MOSI"},
    "I2C1": {"PB6": "I2C1_SCL", "PB7": "I2C1_SDA"},
    "I2C2": {"PB10": "I2C2_SCL", "PB11": "I2C2_SDA"},
    "CAN1": {"PA11": "CAN_RX", "PA12": "CAN_TX"},
    "USB": {"PA11": "USB_DM", "PA12": "USB_DP"},
    "DAC": {"PA4": "DAC_OUT1", "PA5": "DAC_OUT2"},
    "ADC": {"PA0": "ADC1_IN0", "PA1": "ADC1_IN1", "PA2": "ADC1_IN2", "PA3": "ADC1_IN3"},
    "PWM": {"PA0": "TIM2_CH1", "PA1": "TIM2_CH2", "PA6": "TIM3_CH1", "PA7": "TIM3_CH2"},
    "GPIO": {"PC13": "LED_STATUS", "PA0": "GPIO_WAKE", "PB0": "GPIO_TEST"},
    "LIN": {"PA2": "USART2_TX_LIN", "PA3": "USART2_RX_LIN"},
    "RS485": {"PA2": "USART2_TX_485", "PA3": "USART2_RX_485", "PA1": "RS485_DE"},
}

_RP2040_INSTANCE_PINS: Dict[str, Dict[str, str]] = {
    "USART1": {"GP0": "UART0_TX", "GP1": "UART0_RX"},
    "USART2": {"GP4": "UART1_TX", "GP5": "UART1_RX"},
    "SPI1": {"GP16": "SPI0_RX", "GP17": "SPI0_CSn", "GP18": "SPI0_SCK", "GP19": "SPI0_TX"},
    "SPI2": {"GP10": "SPI1_SCK", "GP11": "SPI1_TX", "GP12": "SPI1_RX", "GP13": "SPI1_CSn"},
    "I2C1": {"GP4": "I2C0_SDA", "GP5": "I2C0_SCL"},
    "I2C2": {"GP2": "I2C1_SDA", "GP3": "I2C1_SCL"},
    "ADC": {"GP26": "ADC0", "GP27": "ADC1", "GP28": "ADC2"},
    "PWM": {"GP0": "PWM0_A", "GP1": "PWM0_B", "GP16": "PWM0_A"},
    "GPIO": {"GP25": "LED_STATUS", "GP0": "GPIO_TEST"},
    "USB": {"USB_DP": "USB_DP", "USB_DM": "USB_DM"},
}

_ESP32_INSTANCE_PINS: Dict[str, Dict[str, str]] = {
    "USART1": {"GPIO1": "U0TXD", "GPIO3": "U0RXD"},
    "USART2": {"GPIO17": "U2TXD", "GPIO16": "U2RXD"},
    "SPI1": {"GPIO14": "HSPI_CLK", "GPIO12": "HSPI_MISO", "GPIO13": "HSPI_MOSI", "GPIO15": "HSPI_CS"},
    "SPI2": {"GPIO18": "VSPI_CLK", "GPIO19": "VSPI_MISO", "GPIO23": "VSPI_MOSI", "GPIO5": "VSPI_CS"},
    "I2C1": {"GPIO21": "I2C0_SDA", "GPIO22": "I2C0_SCL"},
    "I2C2": {"GPIO16": "I2C1_SDA", "GPIO17": "I2C1_SCL"},
    "CAN1": {"GPIO4": "TWAI_RX", "GPIO5": "TWAI_TX"},
    "ADC": {"GPIO34": "ADC1_CH6", "GPIO35": "ADC1_CH7", "GPIO32": "ADC1_CH4"},
    "DAC": {"GPIO25": "DAC_1", "GPIO26": "DAC_2"},
    "PWM": {"GPIO2": "LEDC_CH0", "GPIO12": "LEDC_CH1"},
    "GPIO": {"GPIO2": "LED_STATUS", "GPIO4": "GPIO_TEST"},
}

_AGENT_DEFAULT_INSTANCE: Dict[str, str] = {
    "uart": "USART2",
    "spi": "SPI1",
    "i2c": "I2C1",
    "can": "CAN1",
    "usb": "USB",
    "adc": "ADC",
    "dac": "DAC",
    "pwm": "PWM",
    "gpio": "GPIO",
    "lin": "LIN",
    "rs485": "RS485",
}

_INSTANCE_TO_AGENT: Dict[str, str] = {
    "USART1": "uart",
    "USART2": "uart",
    "USART3": "uart",
    "SPI1": "spi",
    "SPI2": "spi",
    "SPI3": "spi",
    "I2C1": "i2c",
    "I2C2": "i2c",
    "CAN1": "can",
    "USB": "usb",
    "ADC": "adc",
    "DAC": "dac",
    "PWM": "pwm",
    "GPIO": "gpio",
    "LIN": "lin",
    "RS485": "rs485",
}

_PROTECTED_PINS: Dict[str, Dict[str, str]] = {
    "stm32": {"PA13": "SWDIO", "PA14": "SWCLK"},
    "rp2040": {"SWDIO": "SWDIO", "SWCLK": "SWCLK"},
    "esp32": {"GPIO6": "SPI_FLASH_CLK", "GPIO7": "SPI_FLASH_D0", "GPIO8": "SPI_FLASH_D1"},
}


def detect_pinmux_family(mcu: str) -> str:
    upper = (mcu or "").upper()
    if "RP2040" in upper or "RP2350" in upper or "PICO" in upper:
        return "rp2040"
    if "ESP32" in upper:
        return "esp32"
    return "stm32"


def get_family_pin_map(mcu: str) -> Dict[str, Dict[str, str]]:
    fam = detect_pinmux_family(mcu)
    if fam == "rp2040":
        return _RP2040_INSTANCE_PINS
    if fam == "esp32":
        return _ESP32_INSTANCE_PINS
    return _STM32_INSTANCE_PINS


def normalize_target_instances(
    targets: List[Any],
    mcu: str = "STM32F103xE",
    pin_overrides: Optional[Dict[str, Dict[str, str]]] = None,
) -> List[Dict[str, Any]]:
    """
    Convert user/UI inputs (e.g. ['uart', 'USART3', {'agent': 'i2c', 'instance': 'I2C2'}])
    into normalized target nodes with concrete physical pins.
    """
    pin_map = get_family_pin_map(mcu)
    overrides = pin_overrides or {}
    nodes: List[Dict[str, Any]] = []
    seen_keys = set()

    for item in targets:
        agent = ""
        instance = ""
        custom_pins: Optional[Dict[str, str]] = None

        if isinstance(item, dict):
            agent = str(item.get("agent") or item.get("protocol") or "").strip().lower()
            instance = str(item.get("instance") or "").strip().upper()
            if isinstance(item.get("pins"), dict):
                custom_pins = {str(k).upper(): str(v) for k, v in item["pins"].items()}
        elif isinstance(item, str):
            raw = item.strip()
            if ":" in raw:
                left, right = raw.split(":", 1)
                agent = left.strip().lower()
                instance = right.strip().upper()
            else:
                upper = raw.upper()
                lower = raw.lower()
                if upper in pin_map or upper in _INSTANCE_TO_AGENT:
                    instance = upper
                    agent = _INSTANCE_TO_AGENT.get(upper, lower)
                else:
                    agent = lower
                    instance = _AGENT_DEFAULT_INSTANCE.get(lower, upper)

        if not instance and agent:
            instance = _AGENT_DEFAULT_INSTANCE.get(agent, agent.upper())
        if not agent and instance:
            agent = _INSTANCE_TO_AGENT.get(instance, instance.lower())
        if not instance:
            continue

        key = f"{agent}:{instance}"
        if key in seen_keys:
            continue
        seen_keys.add(key)

        pins = dict(custom_pins or overrides.get(instance) or pin_map.get(instance) or {})
        nodes.append(
            {
                "id": key,
                "agent": agent,
                "instance": instance,
                "pins": pins,
            }
        )
    return nodes


def build_pinmux_schedule(
    targets: List[Any],
    mcu: str = "STM32F103xE",
    pin_overrides: Optional[Dict[str, Dict[str, str]]] = None,
) -> Dict[str, Any]:
    """
    Analyze physical pin contention across requested agents/instances and
    partition them into minimal conflict-free execution phases.

    Returns phase plans containing explicit deinit_before and pin_mux_actions
    for firmware CMD:DEINIT:<INST> / CMD:MUX:<INST> isolation.
    """
    family = detect_pinmux_family(mcu)
    protected = _PROTECTED_PINS.get(family, _PROTECTED_PINS["stm32"])
    nodes = normalize_target_instances(targets, mcu=mcu, pin_overrides=pin_overrides)

    # Pin ownership matrix & protected pin violation checks
    pin_matrix: Dict[str, List[Dict[str, str]]] = {}
    protected_violations: List[Dict[str, Any]] = []

    for node in nodes:
        for pin, signal in node["pins"].items():
            pin_u = pin.upper()
            pin_matrix.setdefault(pin_u, []).append(
                {
                    "id": node["id"],
                    "agent": node["agent"],
                    "instance": node["instance"],
                    "signal": signal,
                }
            )
            if pin_u in protected:
                protected_violations.append(
                    {
                        "pin": pin_u,
                        "protected_role": protected[pin_u],
                        "requested_by": node["instance"],
                        "agent": node["agent"],
                        "severity": "critical",
                        "message": f"{node['instance']} attempts to claim debug/flash pin {pin_u} ({protected[pin_u]}).",
                    }
                )

    conflicts: List[Dict[str, Any]] = []
    adjacency: Dict[str, set] = {node["id"]: set() for node in nodes}

    for pin, owners in sorted(pin_matrix.items()):
        if len(owners) > 1:
            conflicts.append(
                {
                    "pin": pin,
                    "owners": [o["instance"] for o in owners],
                    "agents": [o["agent"] for o in owners],
                    "signals": {o["instance"]: o["signal"] for o in owners},
                    "resolution": "Isolated into sequential phases with CMD:DEINIT before CMD:MUX",
                }
            )
            for i in range(len(owners)):
                for j in range(i + 1, len(owners)):
                    id_a = owners[i]["id"]
                    id_b = owners[j]["id"]
                    adjacency[id_a].add(id_b)
                    adjacency[id_b].add(id_a)

    # Welsh-Powell greedy graph coloring (highest conflict degree first)
    ordered_nodes = sorted(nodes, key=lambda n: (-len(adjacency[n["id"]]), n["instance"]))
    node_phase: Dict[str, int] = {}
    phases_buckets: List[List[Dict[str, Any]]] = []

    for node in ordered_nodes:
        nid = node["id"]
        forbidden = {node_phase[nbr] for nbr in adjacency[nid] if nbr in node_phase}
        phase_idx = 0
        while phase_idx in forbidden:
            phase_idx += 1
        node_phase[nid] = phase_idx
        while len(phases_buckets) <= phase_idx:
            phases_buckets.append([])
        phases_buckets[phase_idx].append(node)

    # Build ordered phases with concrete CMD:DEINIT and CMD:MUX actions
    phases: List[Dict[str, Any]] = []
    previously_active: Dict[str, Dict[str, Any]] = {}

    for idx, bucket in enumerate(phases_buckets, start=1):
        # Preserve predictable ascending instance order inside each phase
        bucket_sorted = sorted(bucket, key=lambda n: n["instance"])
        deinit_before: List[Dict[str, Any]] = []
        deinit_seen = set()

        for node in bucket_sorted:
            for prev_id in adjacency[node["id"]]:
                prev_node = previously_active.get(prev_id)
                if prev_node and prev_node["instance"] not in deinit_seen:
                    deinit_seen.add(prev_node["instance"])
                    shared_pins = sorted(set(node["pins"].keys()) & set(prev_node["pins"].keys()))
                    deinit_before.append(
                        {
                            "instance": prev_node["instance"],
                            "agent": prev_node["agent"],
                            "shared_pins": shared_pins,
                            "cmd": f"CMD:DEINIT:{prev_node['instance']}",
                        }
                    )

        pin_mux_actions = [
            {
                "instance": node["instance"],
                "agent": node["agent"],
                "pins": node["pins"],
                "cmd": f"CMD:MUX:{node['instance']}",
            }
            for node in bucket_sorted
        ]

        phases.append(
            {
                "phase": idx,
                "agents": [n["agent"] for n in bucket_sorted],
                "instances": [n["instance"] for n in bucket_sorted],
                "targets": bucket_sorted,
                "deinit_before": deinit_before,
                "pin_mux_actions": pin_mux_actions,
            }
        )

        for node in bucket_sorted:
            previously_active[node["id"]] = node

    return {
        "mcu": mcu,
        "family": family,
        "total_targets": len(nodes),
        "total_phases": len(phases),
        "has_conflicts": len(conflicts) > 0,
        "protected_pins": [f"{pin} ({role})" for pin, role in protected.items()],
        "protected_violations": protected_violations,
        "conflicts": conflicts,
        "pin_matrix": pin_matrix,
        "phases": phases,
    }

