# SPDX-License-Identifier: Apache-2.0
"""PinCore ISA draft v0: encodings and instruction builders.

Mirror of src/pc_defs.vh (test/unit/test_isa_sync.py checks they agree).
Each builder returns one 16-bit instruction word, for example::

    set_(LOC["PINS"], 1, delay=3)     # SET PINS, 1 [3]
    jmp("X_DEC", 4)                   # JMP X--, 4
    out(LOC["PINS"], 1, side=0)       # OUT PINS, 1 side 0
"""

from __future__ import annotations

OP: dict[str, int] = {
    "NOP": 0, "JMP": 1, "WAIT": 2, "IN": 3, "OUT": 4,
    "PUSH": 5, "PULL": 6, "MOV": 7, "IRQ": 8, "SET": 9,
}
LOC: dict[str, int] = {
    "PINS": 0, "X": 1, "Y": 2, "NULL": 3, "PINDIRS": 4, "PC": 5, "ISR": 6, "OSR": 7,
}
JMP_COND: dict[str, int] = {
    "ALWAYS": 0, "NOT_X": 1, "X_DEC": 2, "NOT_Y": 3, "Y_DEC": 4,
    "X_NE_Y": 5, "PIN": 6, "NOT_OSRE": 7,
}
WAIT_SRC: dict[str, int] = {"GPIO": 0, "PIN": 1, "IRQ": 2}
MOV_OP: dict[str, int] = {"NONE": 0, "INV": 1, "REV": 2}

CMD: dict[str, int] = {
    "WRITE_IMEM": 0x01, "WRITE_REG": 0x02, "WRITE_TXF": 0x03,
    "READ_RXF": 0x04, "READ_REG": 0x05,
}
REG: dict[str, int] = {
    "CHIP_ID": 0x00, "VERSION": 0x01, "CTRL": 0x02, "STATUS": 0x03,
    "OWNER_LO": 0x04, "OWNER_HI": 0x05, "IRQ": 0x06, "IRQ_MASK": 0x07,
    "E0_BASE": 0x10, "E1_BASE": 0x20,
}
ECFG: dict[str, int] = {
    "DIV_LO": 0, "DIV_HI": 1, "DIV_FRAC": 2, "OUT": 3, "SET": 4,
    "IN": 5, "SIDE": 6, "PULL": 7, "STATE": 8,
}
CHIP_ID = 0x50
VERSION = 0x01


def encode(op: str, operand: int = 0, delay: int = 0, side: int | None = None) -> int:
    """Build an instruction word.

    side=None: plain 4-bit delay (0-15). side=0/1: side-set value in bit 11,
    3-bit delay (0-7); only valid when the engine has SIDESET_EN set.
    """
    if not 0 <= operand <= 0xFF:
        raise ValueError(f"operand {operand} out of range")
    if side is None:
        if not 0 <= delay <= 15:
            raise ValueError(f"delay {delay} out of range 0-15")
        mid = delay
    else:
        if not 0 <= delay <= 7:
            raise ValueError(f"delay {delay} out of range 0-7 when side-set is used")
        mid = (side & 1) << 3 | delay
    return OP[op] << 12 | mid << 8 | operand


def _count(n: int) -> int:
    if not 1 <= n <= 32:
        raise ValueError(f"bit count {n} out of range 1-32")
    return n & 0x1F  # 32 is encoded as 0


def nop(**kw) -> int:
    return encode("NOP", 0, **kw)


def jmp(cond: str, addr: int, **kw) -> int:
    return encode("JMP", JMP_COND[cond] << 5 | (addr & 0x1F), **kw)


def wait(polarity: int, source: str, index: int, **kw) -> int:
    return encode("WAIT", (polarity & 1) << 7 | WAIT_SRC[source] << 5 | (index & 0x1F), **kw)


def in_(src: int, n: int, **kw) -> int:
    return encode("IN", src << 5 | _count(n), **kw)


def out(dest: int, n: int, **kw) -> int:
    return encode("OUT", dest << 5 | _count(n), **kw)


def push(block: bool = True, **kw) -> int:
    return encode("PUSH", int(block), **kw)


def pull(block: bool = True, **kw) -> int:
    return encode("PULL", int(block), **kw)


def mov(dest: int, src: int, op: str = "NONE", **kw) -> int:
    return encode("MOV", dest << 5 | MOV_OP[op] << 3 | src, **kw)


def irq(index: int, clear: bool = False, **kw) -> int:
    return encode("IRQ", int(clear) << 6 | (index & 7), **kw)


def set_(dest: int, value: int, **kw) -> int:
    if not 0 <= value <= 31:
        raise ValueError(f"SET value {value} out of range 0-31")
    return encode("SET", dest << 5 | value, **kw)


def clkdiv(clk_hz: float, tick_hz: float) -> tuple[int, int]:
    """Divider (integer, fraction/256) giving the closest average tick rate."""
    div = clk_hz / tick_hz
    whole = int(div)
    frac = round((div - whole) * 256)
    if frac == 256:
        whole, frac = whole + 1, 0
    if not 1 <= whole <= 0xFFFF:
        raise ValueError(f"divider {div} out of range")
    return whole, frac
