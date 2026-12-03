# SPDX-License-Identifier: Apache-2.0
"""src/pc_defs.vh and sw/pcasm/isa.py must define the same encodings (CLAUDE.md section 11)."""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from sw.pcasm import isa  # noqa: E402

GROUPS = {
    "PC_OP_": isa.OP,
    "PC_LOC_": isa.LOC,
    "PC_JMP_": isa.JMP_COND,
    "PC_WAIT_": isa.WAIT_SRC,
    "PC_MOV_": isa.MOV_OP,
    "PC_CMD_": isa.CMD,
    "PC_REG_": isa.REG,
    "PC_ECFG_": isa.ECFG,
}


def verilog_defines() -> dict[str, int]:
    text = (ROOT / "src" / "pc_defs.vh").read_text()
    out = {}
    for name, value in re.findall(r"`define\s+(\w+)\s+\d+'([dhb][0-9A-Fa-f_]+)", text):
        base = {"d": 10, "h": 16, "b": 2}[value[0]]
        out[name] = int(value[1:].replace("_", ""), base)
    return out


def test_every_verilog_define_matches_python() -> None:
    defs = verilog_defines()
    assert defs, "no defines parsed"
    checked = 0
    for name, value in defs.items():
        if name in ("PC_CHIP_ID", "PC_VERSION"):
            assert getattr(isa, name[3:]) == value, name
            checked += 1
            continue
        for prefix, table in GROUPS.items():
            if name.startswith(prefix):
                key = name[len(prefix):]
                assert key in table, f"{name} missing from isa.py"
                assert table[key] == value, f"{name}: Verilog {value}, Python {table[key]}"
                checked += 1
                break
        else:
            raise AssertionError(f"{name} has no Python group")
    # and nothing in Python that Verilog lacks
    for prefix, table in GROUPS.items():
        for key in table:
            assert f"{prefix}{key}" in defs, f"isa.py has {prefix}{key}, pc_defs.vh does not"
    assert checked == len(defs)
