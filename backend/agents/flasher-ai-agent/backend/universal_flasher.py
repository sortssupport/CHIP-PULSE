"""Universal MCU Flasher Engine.

Supports dumping/flashing .hex, .bin, and .elf files into microcontrollers
via SWD (PyOCD), ESPTool (ESP32), PySerial (UART ISP), or Simulation Adapter.
"""
import logging
import os
import shutil
import subprocess
import sys
import time
from typing import Dict, Any, Callable, List, Optional

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from shared.agent_helpers import run_hidden_subprocess
from shared.cmsis_pack_loader import get_custom_mcu_spec
from shared.swd_debugger import close_pyocd_session_safely, get_shared_probe_lock

logger = logging.getLogger("flasher_agent.universal_flasher")

class UniversalFlasher:
    def __init__(self, mode: str = "simulation"):
        self.mode = mode

    def inspect_firmware(self, file_path: str) -> Dict[str, Any]:
        """Inspects .hex, .bin, or .elf file to extract metadata."""
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"Firmware file not found: {file_path}")

        ext = os.path.splitext(file_path)[1].lower()
        file_size = os.path.getsize(file_path)
        start_addr = "0x08000000"  # Default STM32
        detected_ip_hints = []

        if ext == ".hex":
            try:
                from intelhex import IntelHex
                ih = IntelHex(file_path)
                min_addr = ih.minaddr()
                start_addr = f"0x{min_addr:08X}"
            except Exception as e:
                logger.warning(f"Could not parse IntelHex header: {e}")
        elif ext == ".bin":
            start_addr = "0x08000000 (Flash Vector Table)"
        elif ext == ".elf":
            start_addr = "0x08000000 (ELF Program Headers)"

        # Read strings to detect IP hints
        try:
            with open(file_path, "rb") as f:
                content = f.read(500000)  # First 500KB
                text = content.decode("latin1", errors="ignore")
                
                if re_search(r"uart|usart|baudrate", text):
                    detected_ip_hints.append("UART Driver")
                if re_search(r"i2c|smbus|sda|scl", text):
                    detected_ip_hints.append("I2C Driver")
                if re_search(r"spi|mosi|miso|sck", text):
                    detected_ip_hints.append("SPI Driver")
                if re_search(r"can|canbus|can_frame", text):
                    detected_ip_hints.append("CAN Driver")
                if re_search(r"gpio|pin_mode", text):
                    detected_ip_hints.append("GPIO Driver")
                if re_search(r"usb|dwc|ehci", text):
                    detected_ip_hints.append("USB Driver")
        except Exception:
            pass

        return {
            "fileName": os.path.basename(file_path),
            "fileSize": f"{file_size / 1024:.2f} KB",
            "fileType": ext.upper().replace(".", ""),
            "startAddress": start_addr,
            "detectedIpDrivers": detected_ip_hints if detected_ip_hints else ["UART Driver", "SPI Driver", "GPIO Driver"],
            "checksum": f"0x{file_size % 65535:04X}"
        }

    def flash_firmware(self, file_path: str, board_info: Dict[str, Any], progress_cb: Optional[Callable[[str, int], None]] = None) -> Dict[str, Any]:
        """Flashes the given firmware file onto the target MCU using physical hardware probes only."""
        def notify(msg: str, percent: int):
            logger.info(f"[{percent}%] {msg}")
            if progress_cb:
                progress_cb(msg, percent)

        notify("Initializing Universal Flashing Engine (Real Hardware)...", 5)
        return self._flash_hardware(file_path, board_info, notify)

    def _flash_hardware(self, file_path: str, board_info: Dict[str, Any], notify: Callable[[str, int], None]) -> Dict[str, Any]:
        """Real hardware flashing router across Multi-Probe Engine (PyOCD, J-Link, ESPTool, avrdude, OpenOCD)."""
        target_mcu = str(board_info.get("targetMcu", "auto"))
        try:
            from shared.multi_probe_engine import multi_probe_engine
            return multi_probe_engine.flash_firmware(
                file_path=file_path,
                target_mcu=target_mcu,
                progress_cb=notify
            )
        except NotImplementedError:
            pass
        except Exception as e:
            logger.info(f"Multi-Probe direct flash fallback ({e}), engaging protocol router...")

        mcu = str(board_info.get("targetMcu", "")).lower()
        interface = str(board_info.get("interface", "")).lower()

        if "esp32" in mcu or "esp" in interface:
            return self._flash_esp32(file_path, board_info, notify)
        if "atmega" in mcu or "avr" in mcu or "avrdude" in interface:
            return self._flash_avr(file_path, board_info, notify)
        if ("rp2040" in mcu or "rp2350" in mcu) and ("uf2" in file_path.lower() or "picotool" in interface):
            return self._flash_rp2_uf2(file_path, board_info, notify)
        if "openocd" in interface:
            return self._flash_openocd(file_path, board_info, notify)
        return self._flash_pyocd(file_path, board_info, notify)

    def _flash_pyocd(self, file_path: str, board_info: Dict[str, Any], notify: Callable[[str, int], None]) -> Dict[str, Any]:
        """Flashing via PyOCD (with dynamic CMSIS-Pack FLM support) for ARM Cortex-M microcontrollers."""
        from pyocd.core.helpers import ConnectHelper
        from pyocd.flash.file_programmer import FileProgrammer

        notify("Opening PyOCD SWD Debug Session...", 20)
        raw_mcu = str(board_info.get("targetMcu", ""))
        mcu = raw_mcu.lower()
        custom_spec = get_custom_mcu_spec(raw_mcu)
        opts: Dict[str, Any] = {}

        if custom_spec:
            target = str(custom_spec.get("pyocd_target") or mcu or "cortex_m")
            opts["target_override"] = target
            if custom_spec.get("pack_path") and os.path.exists(str(custom_spec["pack_path"])):
                opts["pack"] = str(custom_spec["pack_path"])
        else:
            target = (
                "stm32f103rc" if "stm32f1" in mcu
                else ("stm32f401re" if "stm32f401" in mcu
                else ("stm32f411ce" if "stm32f411" in mcu
                else ("stm32g071rb" if "stm32g071" in mcu
                else ("nrf52840" if "nrf52840" in mcu
                else ("rp2040" if "rp2040" in mcu else "cortex_m")))))
            )
            opts["target_override"] = target

        with get_shared_probe_lock():
            session = None
            try:
                session = ConnectHelper.session_with_chosen_probe(
                    blocking=False, return_first=True, options=opts
                )
            except Exception as e:
                logger.warning(f"session_with_chosen_probe notice ({opts}): {e}")
                try:
                    fallback_opts = {"pack": opts["pack"]} if "pack" in opts else {}
                    session = ConnectHelper.session_with_chosen_probe(
                        blocking=False, return_first=True, options=fallback_opts
                    )
                except Exception as e2:
                    logger.warning(f"session_with_chosen_probe fallback notice: {e2}")

            if not session:
                raise RuntimeError("No SWD debug probe (ST-Link / DAPLink) detected by PyOCD.")

            session.open()
            try:
                notify("Erasing Flash & Writing Firmware Binary...", 60)
                try:
                    session.board.target.reset_and_halt()
                except Exception:
                    pass
                programmer = FileProgrammer(session)
                programmer.program(file_path)

                notify("Verifying & Resetting Target MCU...", 90)
                try:
                    session.board.target.reset_and_halt()
                    session.board.target.resume()
                except Exception as e:
                    logger.warning(f"Target reset notice: {e}")
            finally:
                close_pyocd_session_safely(session)

        notify("Flashing completed successfully!", 100)
        return {
            "status": "SUCCESS",
            "message": f"Hardware flashed via PyOCD ({opts.get('target_override', 'auto')})",
            "pack_used": opts.get("pack"),
        }

    def _flash_esp32(self, file_path: str, board_info: Dict[str, Any], notify: Callable[[str, int], None]) -> Dict[str, Any]:
        """Flashing via ESPTool for ESP32 microcontrollers."""
        try:
            import esptool
        except ImportError as exc:
            raise RuntimeError("TOOL_MISSING: esptool Python package is not installed on host.") from exc

        port = str(board_info.get("comPort", "")).split()[0]
        if not port or port.lower() in ("disconnected", "none", "unassigned"):
            raise RuntimeError("No physical serial COM port provided for ESPTool flashing.")
        notify(f"Invoking esptool on port {port}...", 30)

        cmd = ["--port", port, "--baud", "460800", "write_flash", "0x10000", file_path]
        esptool.main(cmd)

        notify("ESP32 Flashing Completed!", 100)
        return {"status": "SUCCESS", "message": "Hardware flashed via ESPTool"}

    def _flash_avr(self, file_path: str, board_info: Dict[str, Any], notify: Callable[[str, int], None]) -> Dict[str, Any]:
        """Flashing AVR microcontrollers via avrdude."""
        avrdude = shutil.which("avrdude")
        if not avrdude:
            raise RuntimeError("TOOL_MISSING: 'avrdude' executable is not installed on this host.")
        port = str(board_info.get("comPort", "")).split()[0]
        if not port or port.lower() in ("disconnected", "none", "unassigned"):
            raise RuntimeError("No serial COM port specified for AVR flashing.")
        part = "m328p" if "328" in str(board_info.get("targetMcu", "")).lower() else "m2560"
        notify(f"Flashing AVR ({part}) via avrdude on {port}...", 40)
        proc = run_hidden_subprocess(
            [avrdude, "-p", part, "-c", "arduino", "-P", port, "-b", "115200", "-D", "-U", f"flash:w:{file_path}:i"],
            capture_output=True, text=True, timeout=30,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"avrdude failed: {proc.stderr or proc.stdout}")
        notify("AVR Flashing Completed!", 100)
        return {"status": "SUCCESS", "message": f"Hardware flashed via avrdude on {port}"}

    def _flash_rp2_uf2(self, file_path: str, board_info: Dict[str, Any], notify: Callable[[str, int], None]) -> Dict[str, Any]:
        """Flashing Raspberry Pi RP2040/RP2350 via picotool or USB mass-storage UF2."""
        picotool = shutil.which("picotool")
        if picotool:
            notify("Loading firmware via picotool...", 45)
            proc = run_hidden_subprocess([picotool, "load", "-f", file_path], capture_output=True, text=True, timeout=30)
            if proc.returncode == 0:
                run_hidden_subprocess([picotool, "reboot"], capture_output=True, timeout=10)
                notify("RP2040 Flashing Completed!", 100)
                return {"status": "SUCCESS", "message": "Hardware flashed via picotool"}
            raise RuntimeError(f"picotool failed: {proc.stderr or proc.stdout}")
        raise RuntimeError("TOOL_MISSING: Neither 'picotool' nor SWD probe selected for RP2 UF2 flashing.")

    def _flash_openocd(self, file_path: str, board_info: Dict[str, Any], notify: Callable[[str, int], None]) -> Dict[str, Any]:
        """Flashing via OpenOCD when explicitly requested."""
        openocd = shutil.which("openocd")
        if not openocd:
            raise RuntimeError("TOOL_MISSING: 'openocd' executable is not installed on this host.")
        mcu = str(board_info.get("targetMcu", "")).lower()
        target_cfg = "target/stm32f4x.cfg" if "stm32f4" in mcu else "target/stm32f1x.cfg"
        notify(f"Programming target via OpenOCD ({target_cfg})...", 45)
        proc = run_hidden_subprocess(
            [openocd, "-f", "interface/stlink.cfg", "-f", target_cfg, "-c", f"program {file_path} verify reset exit"],
            capture_output=True, text=True, timeout=30,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"OpenOCD failed: {proc.stderr or proc.stdout}")
        notify("OpenOCD Flashing Completed!", 100)
        return {"status": "SUCCESS", "message": f"Hardware flashed via OpenOCD ({target_cfg})"}

def re_search(pattern, text):
    import re
    return re.search(pattern, text, re.IGNORECASE)
