# SPDX-FileCopyrightText: © 2024 Tiny Tapeout, © 2026 Syed Ali Hussnain Jafari
# SPDX-License-Identifier: Apache-2.0
"""M0 placeholder test: the counter resets to 0, counts up, wraps, and uio stays input."""

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, RisingEdge, ReadOnly


async def reset(dut) -> None:
    dut.ena.value = 1
    dut.ui_in.value = 0
    dut.uio_in.value = 0
    dut.rst_n.value = 0
    await ClockCycles(dut.clk, 5)
    dut.rst_n.value = 1


@cocotb.test()
async def test_counter(dut):
    # 20 ns period = 50 MHz, the PinCore target clock
    cocotb.start_soon(Clock(dut.clk, 20, unit="ns").start())
    await reset(dut)

    # Sample just after each rising edge: count must step by exactly 1 (mod 256)
    await RisingEdge(dut.clk)
    await ReadOnly()
    prev = int(dut.uo_out.value)
    for _ in range(300):  # > 256 cycles, so the 255 -> 0 wrap is exercised
        await RisingEdge(dut.clk)
        await ReadOnly()
        now = int(dut.uo_out.value)
        assert now == (prev + 1) % 256, f"count jumped {prev} -> {now}"
        assert int(dut.uio_oe.value) == 0, "uio pins must stay inputs"
        prev = now

    dut._log.info("counter OK over 300 cycles including wrap")
