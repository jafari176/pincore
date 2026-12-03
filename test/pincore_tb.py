# SPDX-License-Identifier: Apache-2.0
"""Test helpers for PinCore system tests: host SPI driver, protocol models, programs.

Everything here talks to the chip only through its pins (ui_in, uo_out, uio_*),
so the same tests run on the RTL and on the gate-level netlist.
"""

from __future__ import annotations

import sys
from pathlib import Path

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, FallingEdge, ReadOnly, RisingEdge, Timer

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sw.pcasm.isa import (  # noqa: E402
    CMD, ECFG, LOC, REG, clkdiv, in_, irq, jmp, mov, out, pull, push, set_, wait,
)

CLK_HZ = 50_000_000
CLK_NS = 20
P = LOC  # short alias inside programs


# ----------------------------------------------------------------------------
# Pin bookkeeping: several coroutines drive different bits of ui_in
# ----------------------------------------------------------------------------
class InputPort:
    """Shadow of an input vector so each driver changes only its own bits."""

    def __init__(self, handle, value: int = 0) -> None:
        self.handle = handle
        self.value = value
        handle.value = value

    def set_bit(self, bit: int, level: int) -> None:
        self.value = (self.value & ~(1 << bit)) | ((level & 1) << bit)
        self.handle.value = self.value


def bit(handle, n: int) -> int:
    return (int(handle.value) >> n) & 1


# ----------------------------------------------------------------------------
# Host: SPI controller on ui_in[0] SCK, ui_in[1] CS_n, ui_in[2] MOSI; MISO on uo_out[0]
# ----------------------------------------------------------------------------
class Host:
    SCK, CS_N, MOSI = 0, 1, 2

    def __init__(self, dut, ui: InputPort, half_period_cycles: int = 6) -> None:
        self.dut = dut
        self.ui = ui
        self.half = half_period_cycles        # SCK half period, >= 4 system clocks
        ui.set_bit(self.SCK, 0)
        ui.set_bit(self.CS_N, 1)
        ui.set_bit(self.MOSI, 0)

    async def xfer(self, data: list[int]) -> list[int]:
        """One CS-framed transaction; returns the bytes clocked in on MISO."""
        ui, clk = self.ui, self.dut.clk
        ui.set_bit(self.CS_N, 0)
        await ClockCycles(clk, self.half)
        received = []
        for byte in data:
            value = 0
            for i in range(7, -1, -1):
                ui.set_bit(self.MOSI, (byte >> i) & 1)
                await ClockCycles(clk, self.half)
                value = (value << 1) | bit(self.dut.uo_out, 0)   # sample before rising edge
                ui.set_bit(self.SCK, 1)
                await ClockCycles(clk, self.half)
                ui.set_bit(self.SCK, 0)
            received.append(value)
        await ClockCycles(clk, self.half)
        ui.set_bit(self.CS_N, 1)
        await ClockCycles(clk, 2 * self.half)
        return received

    # -- registers ------------------------------------------------------------
    async def write_reg(self, addr: int, *data: int) -> None:
        await self.xfer([CMD["WRITE_REG"], addr, *data])

    async def read_reg(self, addr: int, n: int = 1) -> list[int]:
        return (await self.xfer([CMD["READ_REG"], addr] + [0] * n))[2:]

    async def read_reg1(self, addr: int) -> int:
        return (await self.read_reg(addr))[0]

    # -- program, data ----------------------------------------------------------
    async def load_program(self, engine: int, words: list[int], addr: int = 0) -> None:
        payload = []
        for w in words:
            payload += [w >> 8, w & 0xFF]
        await self.xfer([CMD["WRITE_IMEM"], (engine << 7) | addr] + payload)

    async def write_txf(self, engine: int, *words: int) -> None:
        payload = []
        for w in words:
            payload += [(w >> 24) & 0xFF, (w >> 16) & 0xFF, (w >> 8) & 0xFF, w & 0xFF]
        await self.xfer([CMD["WRITE_TXF"], engine] + payload)

    async def read_rxf(self, engine: int) -> int:
        b = (await self.xfer([CMD["READ_RXF"], engine, 0, 0, 0, 0]))[2:]
        return b[0] << 24 | b[1] << 16 | b[2] << 8 | b[3]

    async def rx_empty(self, engine: int) -> bool:
        return bool((await self.read_reg1(REG["STATUS"])) >> (4 * engine + 3) & 1)

    async def read_rx_words(self, engine: int, n: int, timeout_cycles: int = 200_000) -> list[int]:
        words = []
        waited = 0
        while len(words) < n:
            if await self.rx_empty(engine):
                await ClockCycles(self.dut.clk, 200)
                waited += 200
                assert waited < timeout_cycles, f"timeout: got {len(words)} of {n} words"
                continue
            words.append(await self.read_rxf(engine))
        return words

    # -- engine setup -----------------------------------------------------------
    async def configure(
        self, engine: int, *, div: tuple[int, int] = (1, 0),
        out_pins: tuple[int, int] = (0, 0), set_pins: tuple[int, int] = (0, 0),
        in_base: int = 0, jmp_pin: int = 0, sideset_pin: int | None = None,
        out_right: bool = False, in_right: bool = False, pull_thresh: int = 0,
    ) -> None:
        side = 0
        if sideset_pin is not None:
            side = sideset_pin | 1 << 4
        side |= int(out_right) << 5 | int(in_right) << 6
        cfg = [
            div[0] & 0xFF, div[0] >> 8, div[1],
            out_pins[0] | out_pins[1] << 4,
            set_pins[0] | set_pins[1] << 4,
            in_base | jmp_pin << 4,
            side,
            pull_thresh,
        ]
        base = REG["E1_BASE"] if engine else REG["E0_BASE"]
        await self.write_reg(base + ECFG["DIV_LO"], *cfg)

    async def ctrl(self, enable_mask: int, restart_mask: int = 0) -> None:
        await self.write_reg(REG["CTRL"], enable_mask | restart_mask << 4)


async def start(dut) -> tuple[Host, InputPort]:
    """Start the clock, reset the chip and return a host driver."""
    cocotb.start_soon(Clock(dut.clk, CLK_NS, unit="ns").start())
    ui = InputPort(dut.ui_in, 0)
    host = Host(dut, ui)
    dut.ena.value = 1
    dut.uio_in.value = 0
    dut.rst_n.value = 0
    await ClockCycles(dut.clk, 10)
    dut.rst_n.value = 1
    await ClockCycles(dut.clk, 5)
    return host, ui


# ----------------------------------------------------------------------------
# Protocol models (independent of the chip)
# ----------------------------------------------------------------------------
async def uart_receive(dut, out_bit: int, baud: float, n_bytes: int) -> list[int]:
    """Decode 8N1 frames from uo_out[out_bit]: wait for a start bit, sample mid-bit."""
    bit_ps = round(1e12 / baud)
    data = []
    for _ in range(n_bytes):
        while bit(dut.uo_out, out_bit) == 1:     # idle high -> wait for start edge
            await RisingEdge(dut.clk)
        await Timer(bit_ps // 2, unit="ps")
        assert bit(dut.uo_out, out_bit) == 0, "start bit not low at its middle"
        value = 0
        for i in range(8):
            await Timer(bit_ps, unit="ps")
            value |= bit(dut.uo_out, out_bit) << i
        await Timer(bit_ps, unit="ps")
        assert bit(dut.uo_out, out_bit) == 1, f"stop bit missing after 0x{value:02x}"
        data.append(value)
    return data


async def uart_send(ui: InputPort, in_bit: int, baud: float, data: bytes) -> None:
    """Drive 8N1 frames onto ui_in[in_bit]."""
    bit_ps = round(1e12 / baud)
    for byte in data:
        for level in [0] + [(byte >> i) & 1 for i in range(8)] + [1]:
            ui.set_bit(in_bit, level)
            await Timer(bit_ps, unit="ps")


class SpiTargetModel:
    """SPI mode 0 target: samples MOSI on SCK rise, shifts MISO out after SCK fall."""

    def __init__(self, dut, ui: InputPort, sck: int, mosi: int, cs: int, miso_in_bit: int,
                 replies: list[int]) -> None:
        self.dut, self.ui = dut, ui
        self.sck, self.mosi, self.cs, self.miso = sck, mosi, cs, miso_in_bit
        self.replies = list(replies)
        self.received: list[int] = []

    def _next_reply(self) -> int:
        return self.replies.pop(0) if self.replies else 0

    async def run(self) -> None:
        dut, uo = self.dut, self.dut.uo_out
        await RisingEdge(dut.clk)
        await ReadOnly()
        # start from the pins' current levels, so a CS that is already low at
        # power-up is not mistaken for a select
        prev_sck, prev_cs = bit(uo, self.sck), bit(uo, self.cs)
        shift_in, bits, shift_out = 0, 0, 0
        preloaded: int | None = None      # reply loaded for a byte that has not started yet
        while True:
            await RisingEdge(dut.clk)
            await ReadOnly()
            sck, cs = bit(uo, self.sck), bit(uo, self.cs)
            mosi = bit(uo, self.mosi)
            await FallingEdge(dut.clk)                       # leave ReadOnly before driving
            if prev_cs == 1 and cs == 0:                     # selected: preload first byte
                shift_out = self._next_reply()
                preloaded = shift_out
                shift_in, bits = 0, 0
                self.ui.set_bit(self.miso, (shift_out >> 7) & 1)
            if prev_cs == 0 and cs == 1 and preloaded is not None and bits == 0:
                # deselected before the preloaded byte was clocked: give it back
                self.replies.insert(0, preloaded)
                preloaded = None
            if cs == 0 and prev_sck == 0 and sck == 1:       # rising: sample
                preloaded = None
                shift_in = (shift_in << 1 | mosi) & 0xFF
                bits += 1
                if bits == 8:
                    self.received.append(shift_in)
                    bits = 0
            if cs == 0 and prev_sck == 1 and sck == 0:       # falling: next bit
                if bits == 0:                                # byte boundary inside a frame
                    shift_out = self._next_reply()
                    preloaded = shift_out
                else:
                    shift_out = (shift_out << 1) & 0xFF
                self.ui.set_bit(self.miso, (shift_out >> 7) & 1)
            prev_sck, prev_cs = sck, cs


# ----------------------------------------------------------------------------
# Programs (engine pin numbers; see the pad map in src/project.v)
# ----------------------------------------------------------------------------
# UART TX, 8N1, 8 ticks per bit. OUT/SET pin = engine pin 8 = uo_out[2].
UART_TX = [
    set_(P["PINS"], 1),               # 0: line idles high
    pull(block=True),                 # 1: wait for a byte (line stays high)
    set_(P["PINS"], 0, delay=6),      # 2: start bit  (7 ticks + next 1 = 8)
    set_(P["X"], 7),                  # 3: 8 data bits
    out(P["PINS"], 1, delay=6),       # 4: data bit, LSB first (7 + jmp 1 = 8)
    jmp("X_DEC", 4),                  # 5
    set_(P["PINS"], 1, delay=5),      # 6: stop bit (6 + jmp 1 + pull 1 = 8)
    jmp("ALWAYS", 1),                 # 7
]

# UART RX, 8N1, 8 ticks per bit. IN base = engine pin 8 = ui_in[3]. Byte lands in ISR[31:24].
UART_RX = [
    wait(0, "PIN", 0),                # 0: wait for start bit
    set_(P["X"], 7, delay=10),        # 1: 11 ticks + 1 -> middle of bit 0 (12 = 1.5 bits)
    in_(P["PINS"], 1, delay=6),       # 2: sample a bit (7 + jmp 1 = 8)
    jmp("X_DEC", 2),                  # 3
    push(block=True),                 # 4: byte -> RX FIFO
    wait(1, "PIN", 0),                # 5: wait for the stop bit / idle
    jmp("ALWAYS", 0),                 # 6
]

# SPI controller, mode 0, MSB first, 8-bit. Side-set = SCK on engine pin 9 (uo_out[3]),
# MOSI = OUT pin 10 (uo_out[4]), CS_n = SET pin 11 (uo_out[5]), MISO = IN pin 8 (ui_in[3]).
# Each SCK phase is 2 ticks.
SPI_MODE0 = [
    set_(P["PINS"], 1, side=0),             # 0: CS_n high, SCK low
    pull(block=True, side=0),               # 1: wait for a byte
    out(P["NULL"], 24, side=0),             # 2: drop the unused top 24 bits
    set_(P["PINS"], 0, side=0),             # 3: CS_n low
    set_(P["X"], 7, side=0),                # 4
    out(P["PINS"], 1, side=0, delay=1),     # 5: MOSI = next bit while SCK low
    in_(P["PINS"], 1, side=1),              # 6: SCK high, sample MISO
    jmp("X_DEC", 5, side=1),                # 7
    push(block=True, side=0),               # 8: received byte -> RX FIFO
    set_(P["PINS"], 1, side=0),             # 9: CS_n high
    jmp("ALWAYS", 1, side=0),               # 10
]

# Instruction self-check: results go to the RX FIFO for the host to compare.
ISA_CHECK = [
    set_(P["X"], 5),                        # 0
    set_(P["Y"], 3),                        # 1
    mov(P["ISR"], P["X"]),                  # 2
    push(),                                 # 3  -> 5
    mov(P["ISR"], P["X"], "INV"),           # 4
    push(),                                 # 5  -> ~5
    mov(P["ISR"], P["X"], "REV"),           # 6
    push(),                                 # 7  -> bit-reverse(5)
    jmp("X_NE_Y", 10),                      # 8  5 != 3: jump
    set_(P["X"], 0),                        # 9  (skipped)
    jmp("X_DEC", 10),                       # 10 count X down to 0, then X wraps to -1
    mov(P["ISR"], P["X"]),                  # 11
    push(),                                 # 12 -> 0xFFFFFFFF (RX FIFO now full: blocks until host reads)
    pull(),                                 # 13 host sends 0x12345678
    out(P["X"], 8),                         # 14 X = 0x78 (LSB first)
    out(P["Y"], 8),                         # 15 Y = 0x56
    in_(P["X"], 8),                         # 16 ISR = 0x78   (shift left)
    in_(P["Y"], 8),                         # 17 ISR = 0x7856
    push(),                                 # 18 -> 0x7856
    jmp("NOT_OSRE", 21),                    # 19 16 bits used, threshold 16: OSR empty, no jump
    set_(P["Y"], 9),                        # 20
    mov(P["ISR"], P["Y"]),                  # 21
    push(),                                 # 22 -> 9
    irq(2),                                 # 23 set IRQ flag 2
    wait(1, "IRQ", 2),                      # 24 already set: continue and clear it
    mov(P["ISR"], P["OSR"]),                # 25
    push(),                                 # 26 -> 0x1234 (what is left in OSR)
    jmp("ALWAYS", 27),                      # 27 park
]
ISA_CHECK_EXPECT = [5, 0xFFFFFFFA, 0xA0000000, 0xFFFFFFFF, 0x7856, 9, 0x1234]


def uart_div(baud: float) -> tuple[int, int]:
    return clkdiv(CLK_HZ, baud * 8)
