"""
CMSIS-SVD and CMSIS-Pack (.pack/.zip) Dynamic Ingestion Loader.

Parses real vendor CMSIS-SVD XML files and CMSIS-Pack archives (.pdsc + .svd + .flm)
to extract peripheral register maps, bitfields/enumeratedValues, Flash/RAM memory origins
and sizes, CPU core properties, and flash programming algorithms for unlisted MCUs.
Persists normalized custom MCU definitions to backend/shared/custom_mcus.json so the
compiler/linker, board detector, preflight validator, debugger, and flasher recognize
newly uploaded MCUs dynamically without hardcoding.
"""

from __future__ import annotations

import io
import json
import os
import re
import xml.etree.ElementTree as ET
import zipfile
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple


SHARED_DIR = os.path.dirname(os.path.abspath(__file__))
CUSTOM_MCUS_PATH = os.path.join(SHARED_DIR, "custom_mcus.json")
CUSTOM_PACKS_DIR = os.path.join(SHARED_DIR, "custom_packs")

_CORE_GCC_MAP: Dict[str, Dict[str, Any]] = {
    "cm0": {"arch": "ARM Cortex-M0", "cpu": "cortex-m0", "fpu": None, "float_abi": None},
    "cm0plus": {"arch": "ARM Cortex-M0+", "cpu": "cortex-m0plus", "fpu": None, "float_abi": None},
    "cm0+": {"arch": "ARM Cortex-M0+", "cpu": "cortex-m0plus", "fpu": None, "float_abi": None},
    "cortex-m0": {"arch": "ARM Cortex-M0", "cpu": "cortex-m0", "fpu": None, "float_abi": None},
    "cortex-m0+": {"arch": "ARM Cortex-M0+", "cpu": "cortex-m0plus", "fpu": None, "float_abi": None},
    "cm3": {"arch": "ARM Cortex-M3", "cpu": "cortex-m3", "fpu": None, "float_abi": None},
    "cortex-m3": {"arch": "ARM Cortex-M3", "cpu": "cortex-m3", "fpu": None, "float_abi": None},
    "cm4": {"arch": "ARM Cortex-M4", "cpu": "cortex-m4", "fpu": "fpv4-sp-d16", "float_abi": "hard"},
    "cortex-m4": {"arch": "ARM Cortex-M4", "cpu": "cortex-m4", "fpu": "fpv4-sp-d16", "float_abi": "hard"},
    "cm7": {"arch": "ARM Cortex-M7", "cpu": "cortex-m7", "fpu": "fpv5-d16", "float_abi": "hard"},
    "cortex-m7": {"arch": "ARM Cortex-M7", "cpu": "cortex-m7", "fpu": "fpv5-d16", "float_abi": "hard"},
    "cm23": {"arch": "ARM Cortex-M23", "cpu": "cortex-m23", "fpu": None, "float_abi": None},
    "cortex-m23": {"arch": "ARM Cortex-M23", "cpu": "cortex-m23", "fpu": None, "float_abi": None},
    "cm33": {"arch": "ARM Cortex-M33", "cpu": "cortex-m33", "fpu": "fpv5-sp-d16", "float_abi": "hard"},
    "cortex-m33": {"arch": "ARM Cortex-M33", "cpu": "cortex-m33", "fpu": "fpv5-sp-d16", "float_abi": "hard"},
    "cm55": {"arch": "ARM Cortex-M55", "cpu": "cortex-m55", "fpu": "fpv5-d16", "float_abi": "hard"},
    "cortex-m55": {"arch": "ARM Cortex-M55", "cpu": "cortex-m55", "fpu": "fpv5-d16", "float_abi": "hard"},
}


def _strip_ns(tag: str) -> str:
    if "}" in tag:
        return tag.split("}", 1)[1]
    return tag


def _find_child(elem: ET.Element, name: str) -> Optional[ET.Element]:
    for child in elem:
        if _strip_ns(child.tag) == name:
            return child
    return None


def _iter_children(elem: ET.Element, name: str) -> List[ET.Element]:
    return [child for child in elem if _strip_ns(child.tag) == name]


def _child_text(elem: ET.Element, name: str, default: str = "") -> str:
    child = _find_child(elem, name)
    if child is not None and child.text is not None:
        return child.text.strip()
    return default


def _parse_int(value: Optional[str], default: int = 0) -> int:
    if value is None:
        return default
    raw = str(value).strip()
    if not raw:
        return default
    try:
        if raw.lower().startswith("0x"):
            return int(raw, 16)
        if raw.startswith("#"):
            # SVD binary literal e.g. #0101 or #x1F
            body = raw[1:]
            if body.lower().startswith("x"):
                return int(body[1:], 16)
            return int(body.replace("x", "0").replace("X", "0"), 2)
        return int(raw, 10)
    except ValueError:
        return default


def _normalize_hex_addr(addr: int) -> str:
    return f"0x{addr & 0xFFFFFFFF:08X}"


def _safe_slug(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", name).strip("_") or "custom_mcu"


def _infer_core_spec(core_name: str, fpu_present: Optional[bool] = None, arch_override: Optional[str] = None) -> Dict[str, Any]:
    key = (core_name or "").strip().lower().replace("_", "-")
    if arch_override:
        al = arch_override.lower()
        if "risc-v" in al or "riscv" in al:
            return {
                "arch": arch_override,
                "cpu": "rv32imac",
                "fpu": None,
                "float_abi": None,
            }
        if "xtensa" in al:
            return {"arch": arch_override, "cpu": "esp32", "fpu": None, "float_abi": None}
        if "avr" in al:
            return {"arch": arch_override, "cpu": "atmega328p", "fpu": None, "float_abi": None}

    if "rv32" in key or "riscv" in key or "risc-v" in key:
        return {"arch": "RISC-V RV32", "cpu": key or "rv32imac", "fpu": None, "float_abi": None}
    if "xtensa" in key or "lx6" in key or "lx7" in key:
        return {"arch": "Xtensa LX6", "cpu": "esp32", "fpu": None, "float_abi": None}

    spec = dict(_CORE_GCC_MAP.get(key, _CORE_GCC_MAP["cortex-m3"]))
    if fpu_present is False:
        spec["fpu"] = None
        spec["float_abi"] = None
    return spec


def _parse_svd_field(field_el: ET.Element) -> Optional[Dict[str, Any]]:
    fname = _child_text(field_el, "name")
    if not fname:
        return None
    fdesc = _child_text(field_el, "description")

    bit_offset: Optional[int] = None
    bit_width: Optional[int] = None

    bo_text = _child_text(field_el, "bitOffset")
    bw_text = _child_text(field_el, "bitWidth")
    if bo_text:
        bit_offset = _parse_int(bo_text, 0)
        bit_width = max(1, _parse_int(bw_text, 1)) if bw_text else 1

    if bit_offset is None:
        lsb_text = _child_text(field_el, "lsb")
        msb_text = _child_text(field_el, "msb")
        if lsb_text and msb_text:
            lsb = _parse_int(lsb_text, 0)
            msb = _parse_int(msb_text, lsb)
            if msb < lsb:
                lsb, msb = msb, lsb
            bit_offset = lsb
            bit_width = (msb - lsb) + 1

    if bit_offset is None:
        br_text = _child_text(field_el, "bitRange")
        match = re.match(r"\[?\s*(\d+)\s*:\s*(\d+)\s*\]?", br_text)
        if match:
            msb = int(match.group(1))
            lsb = int(match.group(2))
            if msb < lsb:
                lsb, msb = msb, lsb
            bit_offset = lsb
            bit_width = (msb - lsb) + 1

    if bit_offset is None:
        bit_offset = 0
        bit_width = 1

    enums: List[Dict[str, Any]] = []
    enum_parent = _find_child(field_el, "enumeratedValues")
    if enum_parent is not None:
        for ev in _iter_children(enum_parent, "enumeratedValue"):
            ev_name = _child_text(ev, "name")
            ev_val_raw = _child_text(ev, "value")
            if ev_name or ev_val_raw:
                enums.append(
                    {
                        "name": ev_name or ev_val_raw,
                        "value": _parse_int(ev_val_raw, 0) if ev_val_raw else None,
                        "value_raw": ev_val_raw,
                        "description": _child_text(ev, "description"),
                    }
                )

    return {
        "name": fname,
        "offset": bit_offset,
        "width": max(1, bit_width or 1),
        "description": fdesc,
        "enums": enums,
    }


def parse_svd_bytes(svd_bytes: bytes) -> Dict[str, Any]:
    """
    Parse CMSIS-SVD XML bytes into full device metadata and peripheral register tree.

    Supports <bitOffset>/<bitWidth>, <lsb>/<msb>, <bitRange>[msb:lsb]</bitRange>,
    peripheral derivedFrom inheritance, and <enumeratedValues>.
    """
    root = ET.fromstring(svd_bytes)

    cpu_el = _find_child(root, "cpu")
    cpu_info: Dict[str, Any] = {}
    if cpu_el is not None:
        fpu_txt = _child_text(cpu_el, "fpuPresent").lower()
        cpu_info = {
            "name": _child_text(cpu_el, "name"),
            "revision": _child_text(cpu_el, "revision"),
            "endian": _child_text(cpu_el, "endian", "little"),
            "fpu_present": fpu_txt in ("1", "true", "yes") if fpu_txt else None,
            "mpu_present": _child_text(cpu_el, "mpuPresent").lower() in ("1", "true", "yes"),
            "nvic_prio_bits": _parse_int(_child_text(cpu_el, "nvicPrioBits"), 4),
        }

    device_meta = {
        "name": _child_text(root, "name"),
        "vendor": _child_text(root, "vendor"),
        "series": _child_text(root, "series"),
        "version": _child_text(root, "version"),
        "description": _child_text(root, "description"),
        "address_unit_bits": _parse_int(_child_text(root, "addressUnitBits"), 8),
        "width": _parse_int(_child_text(root, "width"), 32),
        "cpu": cpu_info,
    }

    peripherals: Dict[str, Any] = {}
    periphs_parent = _find_child(root, "peripherals")
    if periphs_parent is None:
        return {"device": device_meta, "peripherals": peripherals}

    raw_nodes: Dict[str, ET.Element] = {}
    for periph in _iter_children(periphs_parent, "peripheral"):
        pname = _child_text(periph, "name")
        if not pname:
            continue
        raw_nodes[pname] = periph

        base_addr = _parse_int(_child_text(periph, "baseAddress"), 0)
        derived_from = periph.attrib.get("derivedFrom")
        regs: List[Dict[str, Any]] = []

        regs_parent = _find_child(periph, "registers")
        if regs_parent is None and derived_from and derived_from in raw_nodes:
            regs_parent = _find_child(raw_nodes[derived_from], "registers")

        if regs_parent is not None:
            for reg in _iter_children(regs_parent, "register"):
                rname = _child_text(reg, "name")
                if not rname:
                    continue
                offset = _parse_int(_child_text(reg, "addressOffset"), 0)
                size_bits = _parse_int(_child_text(reg, "size"), 32)
                access = _child_text(reg, "access", "read-write")
                reset_val = _child_text(reg, "resetValue", "0x00000000")
                desc = _child_text(reg, "description")

                fields: List[Dict[str, Any]] = []
                fields_parent = _find_child(reg, "fields")
                if fields_parent is not None:
                    for field in _iter_children(fields_parent, "field"):
                        parsed_field = _parse_svd_field(field)
                        if parsed_field is not None:
                            fields.append(parsed_field)

                regs.append(
                    {
                        "name": rname,
                        "offset": offset,
                        "address": base_addr + offset,
                        "address_hex": _normalize_hex_addr(base_addr + offset),
                        "size": size_bits,
                        "access": access,
                        "reset_value": reset_val,
                        "description": desc,
                        "fields": fields,
                    }
                )

        if not regs and derived_from and derived_from in peripherals:
            parent_base = peripherals[derived_from]["base_address"]
            for parent_reg in peripherals[derived_from]["registers"]:
                copied = dict(parent_reg)
                copied["address"] = base_addr + copied["offset"]
                copied["address_hex"] = _normalize_hex_addr(copied["address"])
                regs.append(copied)

        peripherals[pname] = {
            "name": pname,
            "base_address": base_addr,
            "base_address_hex": _normalize_hex_addr(base_addr),
            "group": _child_text(periph, "groupName", pname),
            "description": _child_text(periph, "description"),
            "derived_from": derived_from,
            "registers": regs,
        }

    return {"device": device_meta, "peripherals": peripherals}


def _collect_memory_from_pdsc_node(node: ET.Element, memories: List[Dict[str, Any]]) -> None:
    for mem in _iter_children(node, "memory"):
        mem_id = (mem.attrib.get("id") or mem.attrib.get("name") or "").upper()
        access = (mem.attrib.get("access") or "").lower()
        start = _parse_int(mem.attrib.get("start"), -1)
        size = _parse_int(mem.attrib.get("size"), 0)
        if start >= 0 and size > 0:
            memories.append({"id": mem_id, "access": access, "start": start, "size": size})


def _parse_pdsc_xml(pdsc_bytes: bytes) -> Dict[str, Any]:
    """
    Extract MCU devices, CPU configs, Flash/RAM regions, SVD paths, and FLM paths
    from a CMSIS-Pack .pdsc manifest.
    """
    root = ET.fromstring(pdsc_bytes)
    vendor = _child_text(root, "vendor")
    pack_name = _child_text(root, "name")
    pack_desc = _child_text(root, "description")
    devices_parent = _find_child(root, "devices")
    extracted_devices: List[Dict[str, Any]] = []

    if devices_parent is None:
        return {
            "vendor": vendor,
            "pack_name": pack_name,
            "description": pack_desc,
            "devices": extracted_devices,
        }

    def walk_device_hierarchy(
        elem: ET.Element,
        inherited_proc: Dict[str, Any],
        inherited_memories: List[Dict[str, Any]],
        inherited_svd: Optional[str],
        inherited_flms: List[str],
    ) -> None:
        proc = dict(inherited_proc)
        for p_el in _iter_children(elem, "processor"):
            if p_el.attrib.get("Dcore"):
                proc["Dcore"] = p_el.attrib["Dcore"]
            if p_el.attrib.get("Dclock"):
                proc["Dclock"] = _parse_int(p_el.attrib["Dclock"], 0)
            if p_el.attrib.get("Dfpu"):
                proc["Dfpu"] = p_el.attrib["Dfpu"]
            if p_el.attrib.get("Dendian"):
                proc["Dendian"] = p_el.attrib["Dendian"]

        memories = list(inherited_memories)
        _collect_memory_from_pdsc_node(elem, memories)

        svd_path = inherited_svd
        for dbg in _iter_children(elem, "debug"):
            if dbg.attrib.get("svd"):
                svd_path = dbg.attrib["svd"].replace("\\", "/")

        flms = list(inherited_flms)
        for algo in _iter_children(elem, "algorithm"):
            algo_name = algo.attrib.get("name")
            if algo_name:
                norm = algo_name.replace("\\", "/")
                if norm not in flms:
                    flms.append(norm)

        tag = _strip_ns(elem.tag)
        if tag in ("device", "variant"):
            dname = elem.attrib.get("Dname") or elem.attrib.get("Dvariant")
            if dname:
                flash_region = None
                ram_region = None
                for mem in memories:
                    mid = mem["id"]
                    if "IROM" in mid or "FLASH" in mid or ("rx" in mem["access"] and "w" not in mem["access"]):
                        if flash_region is None or mem["size"] > flash_region["size"]:
                            flash_region = mem
                    elif "IRAM" in mid or "RAM" in mid or "SRAM" in mid or ("rw" in mem["access"]):
                        if ram_region is None or mem["size"] > ram_region["size"]:
                            ram_region = mem

                freq_hz = proc.get("Dclock", 0)
                freq_mhz = round(freq_hz / 1_000_000) if freq_hz >= 1_000_000 else 72

                extracted_devices.append(
                    {
                        "name": dname,
                        "vendor": elem.attrib.get("Dvendor") or vendor,
                        "core": proc.get("Dcore", "Cortex-M3"),
                        "fpu_present": str(proc.get("Dfpu", "")).upper() not in ("", "NO_FPU", "0"),
                        "freq_mhz": freq_mhz,
                        "flash_origin": _normalize_hex_addr(flash_region["start"]) if flash_region else "0x08000000",
                        "flash_kb": max(1, (flash_region["size"] // 1024)) if flash_region else 256,
                        "ram_origin": _normalize_hex_addr(ram_region["start"]) if ram_region else "0x20000000",
                        "ram_kb": max(1, (ram_region["size"] // 1024)) if ram_region else 48,
                        "svd_rel_path": svd_path,
                        "flm_rel_paths": flms,
                    }
                )

        for child in elem:
            ctag = _strip_ns(child.tag)
            if ctag in ("family", "subFamily", "device", "variant"):
                walk_device_hierarchy(child, proc, memories, svd_path, flms)

    for fam in _iter_children(devices_parent, "family"):
        walk_device_hierarchy(fam, {}, [], None, [])

    return {
        "vendor": vendor,
        "pack_name": pack_name,
        "description": pack_desc,
        "devices": extracted_devices,
    }


def _read_custom_store() -> Dict[str, Any]:
    if not os.path.exists(CUSTOM_MCUS_PATH):
        return {"mcus": {}, "updated_at": None}
    try:
        with open(CUSTOM_MCUS_PATH, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, dict) and isinstance(data.get("mcus"), dict):
            return data
    except Exception:
        pass
    return {"mcus": {}, "updated_at": None}


def _write_custom_store(store: Dict[str, Any]) -> None:
    os.makedirs(SHARED_DIR, exist_ok=True)
    store["updated_at"] = datetime.now(timezone.utc).isoformat()
    with open(CUSTOM_MCUS_PATH, "w", encoding="utf-8") as fh:
        json.dump(store, fh, indent=2)


def _match_zip_member(names: List[str], rel_path: Optional[str]) -> Optional[str]:
    if not rel_path:
        return None
    target = rel_path.replace("\\", "/").lstrip("./").lower()
    for name in names:
        norm = name.replace("\\", "/").lstrip("./").lower()
        if norm == target or norm.endswith("/" + target) or os.path.basename(norm) == os.path.basename(target):
            return name
    return None


def _save_parsed_peripherals_cache(pack_dir: str, mcu_name: str, parsed_svd: Dict[str, Any]) -> str:
    os.makedirs(pack_dir, exist_ok=True)
    cache_path = os.path.join(pack_dir, f"{_safe_slug(mcu_name)}.peripherals.json")
    with open(cache_path, "w", encoding="utf-8") as fh:
        json.dump(parsed_svd.get("peripherals", {}), fh)
    return cache_path


def load_svd_or_pack(
    filename: str,
    raw_bytes: bytes,
    *,
    mcu_name: Optional[str] = None,
    flash_kb: Optional[int] = None,
    ram_kb: Optional[int] = None,
    flash_origin: Optional[str] = None,
    ram_origin: Optional[str] = None,
    arch: Optional[str] = None,
    freq_mhz: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Ingest a vendor CMSIS-SVD (.svd/.xml) or CMSIS-Pack (.pack/.zip) archive.

    Extracts registers/bitfields, memory origins, CPU architecture, and .flm flash
    algorithms, saves artifacts under backend/shared/custom_packs/, and registers
    every discovered MCU inside backend/shared/custom_mcus.json.
    """
    if not raw_bytes:
        raise ValueError("Uploaded SVD/PACK file is empty.")

    os.makedirs(CUSTOM_PACKS_DIR, exist_ok=True)
    lower_name = (filename or "custom.svd").lower()
    is_zip_pack = lower_name.endswith(".pack") or lower_name.endswith(".zip") or raw_bytes[:2] == b"PK"

    store = _read_custom_store()
    mcus_map: Dict[str, Any] = store.setdefault("mcus", {})
    registered_devices: List[Dict[str, Any]] = []
    primary_peripherals: Dict[str, Any] = {}
    pack_slug = _safe_slug(os.path.splitext(os.path.basename(filename or "custom_pack"))[0])
    pack_dir = os.path.join(CUSTOM_PACKS_DIR, pack_slug)
    os.makedirs(pack_dir, exist_ok=True)

    if is_zip_pack:
        pack_file_saved = os.path.join(pack_dir, os.path.basename(filename or f"{pack_slug}.pack"))
        with open(pack_file_saved, "wb") as fh:
            fh.write(raw_bytes)

        with zipfile.ZipFile(io.BytesIO(raw_bytes), "r") as zf:
            names = zf.namelist()
            pdsc_candidates = [n for n in names if n.lower().endswith(".pdsc")]
            svd_candidates = [n for n in names if n.lower().endswith(".svd")]
            flm_candidates = [n for n in names if n.lower().endswith(".flm")]

            saved_svd_paths: Dict[str, Tuple[str, Dict[str, Any], str]] = {}
            for member in svd_candidates:
                svd_bytes = zf.read(member)
                parsed_svd = parse_svd_bytes(svd_bytes)
                out_svd = os.path.join(pack_dir, os.path.basename(member))
                with open(out_svd, "wb") as sfh:
                    sfh.write(svd_bytes)
                cache_path = _save_parsed_peripherals_cache(pack_dir, os.path.splitext(os.path.basename(member))[0], parsed_svd)
                saved_svd_paths[member] = (out_svd, parsed_svd, cache_path)
                if not primary_peripherals and parsed_svd.get("peripherals"):
                    primary_peripherals = parsed_svd["peripherals"]

            saved_flm_paths: Dict[str, str] = {}
            for member in flm_candidates:
                out_flm = os.path.join(pack_dir, os.path.basename(member))
                with open(out_flm, "wb") as ffh:
                    ffh.write(zf.read(member))
                saved_flm_paths[member] = out_flm

            pdsc_data: Dict[str, Any] = {"devices": [], "vendor": "", "pack_name": pack_slug}
            if pdsc_candidates:
                pdsc_data = _parse_pdsc_xml(zf.read(pdsc_candidates[0]))

            pdsc_devices = pdsc_data.get("devices", [])
            if not pdsc_devices and saved_svd_paths:
                first_member, (out_svd, parsed_svd, cache_path) = next(iter(saved_svd_paths.items()))
                dev_meta = parsed_svd.get("device", {})
                inferred_name = mcu_name or dev_meta.get("name") or pack_slug
                pdsc_devices = [
                    {
                        "name": inferred_name,
                        "vendor": dev_meta.get("vendor") or pdsc_data.get("vendor") or "Custom",
                        "core": (dev_meta.get("cpu") or {}).get("name") or "CM3",
                        "fpu_present": (dev_meta.get("cpu") or {}).get("fpu_present"),
                        "freq_mhz": freq_mhz or 72,
                        "flash_origin": flash_origin or "0x08000000",
                        "flash_kb": flash_kb or 256,
                        "ram_origin": ram_origin or "0x20000000",
                        "ram_kb": ram_kb or 48,
                        "svd_rel_path": first_member,
                        "flm_rel_paths": list(saved_flm_paths.keys()),
                    }
                ]

            if not pdsc_devices:
                raise ValueError("CMSIS-Pack contains neither .pdsc device declarations nor .svd files.")

            for dev in pdsc_devices:
                dname = mcu_name if (mcu_name and len(pdsc_devices) == 1) else dev["name"]
                matched_svd_member = _match_zip_member(list(saved_svd_paths.keys()), dev.get("svd_rel_path"))
                if not matched_svd_member and saved_svd_paths:
                    matched_svd_member = next(iter(saved_svd_paths.keys()))

                svd_file_path = saved_svd_paths[matched_svd_member][0] if matched_svd_member else None
                cache_path = saved_svd_paths[matched_svd_member][2] if matched_svd_member else None
                periph_dict = saved_svd_paths[matched_svd_member][1]["peripherals"] if matched_svd_member else {}
                if periph_dict and not primary_peripherals:
                    primary_peripherals = periph_dict

                matched_flms = []
                for flm_rel in dev.get("flm_rel_paths", []):
                    flm_m = _match_zip_member(list(saved_flm_paths.keys()), flm_rel)
                    if flm_m and saved_flm_paths[flm_m] not in matched_flms:
                        matched_flms.append(saved_flm_paths[flm_m])

                core_spec = _infer_core_spec(dev.get("core", "CM3"), dev.get("fpu_present"), arch)
                entry = {
                    "name": dname,
                    "vendor": dev.get("vendor") or pdsc_data.get("vendor") or "Custom",
                    "flash_kb": int(flash_kb or dev.get("flash_kb") or 256),
                    "ram_kb": int(ram_kb or dev.get("ram_kb") or 48),
                    "flash_origin": flash_origin or dev.get("flash_origin") or "0x08000000",
                    "ram_origin": ram_origin or dev.get("ram_origin") or "0x20000000",
                    "freq_mhz": int(freq_mhz or dev.get("freq_mhz") or 72),
                    "arch": core_spec["arch"],
                    "cpu": core_spec["cpu"],
                    "fpu": core_spec["fpu"],
                    "float_abi": core_spec["float_abi"],
                    "pyocd_target": dname.lower(),
                    "svd_path": svd_file_path,
                    "peripherals_cache": cache_path,
                    "pack_path": pack_file_saved,
                    "flm_paths": matched_flms,
                    "peripherals_count": len(periph_dict),
                    "registers_count": sum(len(p.get("registers", [])) for p in periph_dict.values()),
                    "source_type": "pack",
                    "custom": True,
                }
                mcus_map[dname] = entry
                registered_devices.append(entry)

        _write_custom_store(store)
        primary = registered_devices[0]
        return {
            "status": "ok",
            "source_type": "pack",
            "primary_mcu": primary["name"],
            "devices": registered_devices,
            "peripherals_count": primary["peripherals_count"],
            "registers_count": primary["registers_count"],
            "pack_path": pack_file_saved,
            "peripherals": primary_peripherals,
        }

    # Plain CMSIS-SVD XML upload
    parsed_svd = parse_svd_bytes(raw_bytes)
    dev_meta = parsed_svd.get("device", {})
    peripherals = parsed_svd.get("peripherals", {})
    resolved_name = (
        mcu_name
        or dev_meta.get("name")
        or os.path.splitext(os.path.basename(filename or "CustomMCU"))[0]
    )
    resolved_slug = _safe_slug(resolved_name)
    out_svd = os.path.join(pack_dir, f"{resolved_slug}.svd")
    with open(out_svd, "wb") as sfh:
        sfh.write(raw_bytes)
    cache_path = _save_parsed_peripherals_cache(pack_dir, resolved_name, parsed_svd)

    cpu_meta = dev_meta.get("cpu") or {}
    core_spec = _infer_core_spec(cpu_meta.get("name", "CM3"), cpu_meta.get("fpu_present"), arch)

    # Heuristic fallback for common non-0x08000000 ARM families if flash_origin isn't explicitly passed
    inferred_flash_origin = flash_origin
    if not inferred_flash_origin:
        upper_all = f"{resolved_name} {dev_meta.get('vendor', '')} {dev_meta.get('series', '')}".upper()
        if any(tok in upper_all for tok in ("NRF52", "NRF53", "NRF54", "NORDIC", "ATSAM", "SAMD", "LPC", "EFR32", "EFM32", "KINETIS", "MK")):
            inferred_flash_origin = "0x00000000"
        elif any(tok in upper_all for tok in ("RP2040", "RP2350", "XIP")):
            inferred_flash_origin = "0x10000000"
        elif "RISC-V" in core_spec["arch"] or "RV32" in core_spec["arch"]:
            inferred_flash_origin = "0x00000000"
        else:
            inferred_flash_origin = "0x08000000"

    entry = {
        "name": resolved_name,
        "vendor": dev_meta.get("vendor") or "Custom",
        "flash_kb": int(flash_kb or 256),
        "ram_kb": int(ram_kb or 48),
        "flash_origin": inferred_flash_origin,
        "ram_origin": ram_origin or "0x20000000",
        "freq_mhz": int(freq_mhz or 72),
        "arch": core_spec["arch"],
        "cpu": core_spec["cpu"],
        "fpu": core_spec["fpu"],
        "float_abi": core_spec["float_abi"],
        "pyocd_target": resolved_name.lower(),
        "svd_path": out_svd,
        "peripherals_cache": cache_path,
        "pack_path": None,
        "flm_paths": [],
        "peripherals_count": len(peripherals),
        "registers_count": sum(len(p.get("registers", [])) for p in peripherals.values()),
        "source_type": "svd",
        "custom": True,
    }
    mcus_map[resolved_name] = entry
    _write_custom_store(store)
    return {
        "status": "ok",
        "source_type": "svd",
        "primary_mcu": resolved_name,
        "devices": [entry],
        "peripherals_count": entry["peripherals_count"],
        "registers_count": entry["registers_count"],
        "pack_path": None,
        "peripherals": peripherals,
    }


def load_custom_mcus() -> Dict[str, Dict[str, Any]]:
    """Return normalized dictionary of all persisted custom MCUs from custom_mcus.json."""
    store = _read_custom_store()
    result: Dict[str, Dict[str, Any]] = {}
    for name, raw in store.get("mcus", {}).items():
        if not isinstance(raw, dict):
            continue
        result[name] = {
            "name": name,
            "vendor": raw.get("vendor", "Custom"),
            "flash_kb": int(raw.get("flash_kb", 256)),
            "ram_kb": int(raw.get("ram_kb", 48)),
            "flash_origin": raw.get("flash_origin", "0x08000000"),
            "ram_origin": raw.get("ram_origin", "0x20000000"),
            "freq_mhz": int(raw.get("freq_mhz", 72)),
            "arch": raw.get("arch", "ARM Cortex-M3"),
            "cpu": raw.get("cpu", "cortex-m3"),
            "fpu": raw.get("fpu"),
            "float_abi": raw.get("float_abi"),
            "pyocd_target": raw.get("pyocd_target", name.lower()),
            "svd_path": raw.get("svd_path"),
            "peripherals_cache": raw.get("peripherals_cache"),
            "pack_path": raw.get("pack_path"),
            "flm_paths": raw.get("flm_paths", []),
            "peripherals_count": int(raw.get("peripherals_count", 0)),
            "registers_count": int(raw.get("registers_count", 0)),
            "custom": True,
        }
    return result


def get_custom_mcu_spec(mcu_name: str) -> Optional[Dict[str, Any]]:
    """Lookup custom MCU entry by exact or case-insensitive name."""
    mcus = load_custom_mcus()
    if mcu_name in mcus:
        return mcus[mcu_name]
    lower = (mcu_name or "").strip().lower()
    for name, spec in mcus.items():
        if name.lower() == lower:
            return spec
    return None


def get_custom_svd_peripherals(mcu_name: Optional[str] = None) -> Dict[str, Any]:
    """
    Load parsed SVD peripheral tree from disk cache (or re-parse saved .svd file)
    for a custom MCU, or the most recently registered custom MCU if mcu_name is omitted.
    """
    mcus = load_custom_mcus()
    if not mcus:
        return {}
    entry = get_custom_mcu_spec(mcu_name) if mcu_name else None
    if entry is None:
        # Take the last registered custom MCU
        entry = list(mcus.values())[-1]

    cache_path = entry.get("peripherals_cache")
    if cache_path and os.path.exists(cache_path):
        try:
            with open(cache_path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, dict):
                return data
        except Exception:
            pass

    svd_path = entry.get("svd_path")
    if svd_path and os.path.exists(svd_path):
        try:
            with open(svd_path, "rb") as fh:
                return parse_svd_bytes(fh.read()).get("peripherals", {})
        except Exception:
            pass
    return {}


def merge_into_mcu_specs(base_specs: Dict[str, Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """Return a merged dictionary containing base MCU specs plus all custom uploaded MCUs."""
    merged = {k: dict(v) for k, v in base_specs.items()}
    for name, spec in load_custom_mcus().items():
        merged[name] = {
            "flash_kb": spec["flash_kb"],
            "ram_kb": spec["ram_kb"],
            "flash_origin": spec["flash_origin"],
            "ram_origin": spec["ram_origin"],
            "arch": spec["arch"],
            "cpu": spec["cpu"],
            "fpu": spec["fpu"],
            "float_abi": spec["float_abi"],
            "freq_mhz": spec["freq_mhz"],
            "pyocd_target": spec["pyocd_target"],
            "svd_path": spec.get("svd_path"),
            "pack_path": spec.get("pack_path"),
            "flm_paths": spec.get("flm_paths", []),
            "vendor": spec.get("vendor", "Custom"),
            "peripherals_count": spec.get("peripherals_count", 0),
            "registers_count": spec.get("registers_count", 0),
            "custom": True,
        }
    return merged


# ==============================================================================
# 5. CLOUD CMSIS-PACK AUTO-FETCHER & KEIL CDN CLIENT
# ==============================================================================

KEIL_PACK_INDEX_URL = "https://www.keil.com/pack/index.pidx"
KEIL_PACK_CDN_BASE = "https://www.keil.com/pack/"

# Curated high-availability index of official vendor CMSIS-Packs
CLOUD_CMSIS_PACK_REGISTRY: List[Dict[str, Any]] = [
    {
        "vendor": "Keil",
        "name": "STM32F1xx_DFP",
        "version": "2.4.1",
        "description": "STMicroelectronics STM32F1 Series Device Support and SVD Peripherals",
        "url": "https://www.keil.com/pack/Keil.STM32F1xx_DFP.2.4.1.pack",
        "devices": ["STM32F103C8", "STM32F103RB", "STM32F103RC", "STM32F103RE", "STM32F103ZE"]
    },
    {
        "vendor": "Keil",
        "name": "STM32F4xx_DFP",
        "version": "2.17.1",
        "description": "STMicroelectronics STM32F4 Series Device Support and SVD Peripherals",
        "url": "https://www.keil.com/pack/Keil.STM32F4xx_DFP.2.17.1.pack",
        "devices": ["STM32F401RE", "STM32F411CE", "STM32F407VG", "STM32F429ZI", "STM32F446RE"]
    },
    {
        "vendor": "Keil",
        "name": "STM32H7xx_DFP",
        "version": "3.1.1",
        "description": "STMicroelectronics STM32H7 Series Dual-Core and High-Performance Support",
        "url": "https://www.keil.com/pack/Keil.STM32H7xx_DFP.3.1.1.pack",
        "devices": ["STM32H743ZI", "STM32H753ZI", "STM32H723ZG", "STM32H7A3ZI"]
    },
    {
        "vendor": "Keil",
        "name": "STM32G0xx_DFP",
        "version": "1.5.0",
        "description": "STMicroelectronics STM32G0 Series Cortex-M0+ Entry-Level Support",
        "url": "https://www.keil.com/pack/Keil.STM32G0xx_DFP.1.5.0.pack",
        "devices": ["STM32G071RB", "STM32G031K8", "STM32G0B1RE"]
    },
    {
        "vendor": "NordicSemiconductor",
        "name": "nRF_DeviceFamilyPack",
        "version": "8.44.1",
        "description": "Nordic Semiconductor nRF51, nRF52, nRF53, nRF91 Device Family Pack",
        "url": "https://www.keil.com/pack/NordicSemiconductor.nRF_DeviceFamilyPack.8.44.1.pack",
        "devices": ["nRF52840_xxAA", "nRF52833_xxAA", "nRF52832_xxAA", "nRF5340_xxAA"]
    },
    {
        "vendor": "RaspberryPi",
        "name": "RP2040_DFP",
        "version": "1.1.0",
        "description": "Raspberry Pi RP2040 Dual Cortex-M0+ Device Family Pack and SVD",
        "url": "https://www.keil.com/pack/RaspberryPi.RP2040_DFP.1.1.0.pack",
        "devices": ["RP2040"]
    },
    {
        "vendor": "NXP",
        "name": "LPC1700_DFP",
        "version": "2.7.2",
        "description": "NXP LPC1700 Cortex-M3 Series Support",
        "url": "https://www.keil.com/pack/NXP.LPC1700_DFP.2.7.2.pack",
        "devices": ["LPC1768", "LPC1769"]
    },
    {
        "vendor": "NXP",
        "name": "LPC55S69_DFP",
        "version": "13.0.0",
        "description": "NXP LPC55S69 Dual Cortex-M33 TrustZone Device Family Pack",
        "url": "https://www.keil.com/pack/NXP.LPC55S69_DFP.13.0.0.pack",
        "devices": ["LPC55S69"]
    },
    {
        "vendor": "Renesas",
        "name": "RA_DFP",
        "version": "5.0.0",
        "description": "Renesas Flexible Software Package (FSP) RA Family Cortex-M Pack",
        "url": "https://www.keil.com/pack/Renesas.RA_DFP.5.0.0.pack",
        "devices": ["R7FA6M5BH", "R7FA4M1AB", "R7FA2E1A9"]
    },
    {
        "vendor": "TexasInstruments",
        "name": "MSPM0G_DFP",
        "version": "1.3.0",
        "description": "Texas Instruments MSPM0G Cortex-M0+ Microcontroller Family Pack",
        "url": "https://www.keil.com/pack/TexasInstruments.MSPM0G_DFP.1.3.0.pack",
        "devices": ["MSPM0G3507", "MSPM0G1507"]
    },
    {
        "vendor": "Microchip",
        "name": "SAMD21_DFP",
        "version": "3.5.120",
        "description": "Microchip / Atmel SAMD21 Series Cortex-M0+ Device Support",
        "url": "https://www.keil.com/pack/Microchip.SAMD21_DFP.3.5.120.pack",
        "devices": ["ATSAMD21G18A", "ATSAMD21E18A"]
    },
    {
        "vendor": "WCH",
        "name": "CH32V_DFP",
        "version": "1.0.4",
        "description": "WCH QingKe RISC-V Microcontrollers (CH32V003, CH32V203, CH32V307)",
        "url": "https://www.keil.com/pack/WCH.CH32V_DFP.1.0.4.pack",
        "devices": ["CH32V003", "CH32V203", "CH32V307"]
    },
    {
        "vendor": "GigaDevice",
        "name": "GD32F10x_DFP",
        "version": "2.0.2",
        "description": "GigaDevice GD32F10x Series Cortex-M3 Device Family Pack",
        "url": "https://www.keil.com/pack/GigaDevice.GD32F10x_DFP.2.0.2.pack",
        "devices": ["GD32F103CB", "GD32F103RC", "GD32F103RE"]
    }
]


def search_cloud_pack_index(query: str, limit: int = 15) -> List[Dict[str, Any]]:
    """
    Search the CMSIS-Pack catalog by vendor, pack name, device name, or keyword.
    """
    q = (query or "").strip().lower()
    if not q:
        return CLOUD_CMSIS_PACK_REGISTRY[:limit]

    matches = []
    for entry in CLOUD_CMSIS_PACK_REGISTRY:
        score = 0
        v = entry["vendor"].lower()
        n = entry["name"].lower()
        d = entry["description"].lower()
        devs = [x.lower() for x in entry.get("devices", [])]

        if q in v: score += 10
        if q in n: score += 20
        if any(q in dev for dev in devs): score += 30
        if q in d: score += 5

        if score > 0:
            matches.append((score, entry))

    matches.sort(key=lambda x: x[0], reverse=True)
    return [m[1] for m in matches[:limit]]


def download_and_ingest_pack_from_url(
    url: str,
    custom_name: Optional[str] = None,
    timeout_sec: float = 30.0
) -> Dict[str, Any]:
    """
    Download a CMSIS-Pack or SVD from a remote URL (Keil CDN, GitHub, vendor site),
    extract its memory map, CPU core properties, and peripheral SVD registers,
    and persist into custom_mcus.json.
    """
    import urllib.request
    import urllib.error
    import ssl

    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE

    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Antigravity-CMSIS-Pack-AutoFetcher/2.0"}
    )

    try:
        with urllib.request.urlopen(req, timeout=timeout_sec, context=ctx) as resp:
            content = resp.read()
    except Exception as e:
        raise RuntimeError(f"Failed to download remote CMSIS pack from {url}: {e}")

    filename = custom_name or os.path.basename(url) or "downloaded_pack.pack"
    return ingest_cmsis_artifact(content, filename=filename)


def fetch_remote_cmsis_pack(
    vendor: str,
    pack_name: str,
    version: Optional[str] = None
) -> Dict[str, Any]:
    """
    Auto-fetch official CMSIS-Pack directly from Keil/Arm CDN by vendor and pack name.
    """
    v_clean = vendor.strip()
    p_clean = pack_name.strip()
    target_url = None

    for entry in CLOUD_CMSIS_PACK_REGISTRY:
        if entry["vendor"].lower() == v_clean.lower() and entry["name"].lower() == p_clean.lower():
            target_url = entry["url"]
            break

    if not target_url:
        ver_suffix = f".{version}" if version else ""
        target_url = f"{KEIL_PACK_CDN_BASE}{v_clean}.{p_clean}{ver_suffix}.pack"

    return download_and_ingest_pack_from_url(target_url, custom_name=f"{v_clean}.{p_clean}.pack")


