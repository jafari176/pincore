# SPDX-License-Identifier: Apache-2.0
"""pc_sync: reset value and exactly 2 cycles of latency."""

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, FallingEdge, ReadOnly, RisingEdge


@cocotb.test()
async def reset_value_and_latency(dut):
    cocotb.start_soon(Clock(dut.clk, 20, unit="ns").start())
    dut.d.value = 0
    dut.rst_n.value = 0
    await ClockCycles(dut.clk, 2)
    await ReadOnly()
    assert int(dut.q.value) == 0b1010, "q must hold RESET_VAL during reset"

    await FallingEdge(dut.clk)
    dut.rst_n.value = 1
    await ClockCycles(dut.clk, 3)          # pipeline now holds d = 0

    await FallingEdge(dut.clk)
    dut.d.value = 0b0101
    await RisingEdge(dut.clk)              # edge 1: value in stage 1
    await ReadOnly()
    assert int(dut.q.value) == 0, "q changed after 1 cycle (expected 2)"
    await RisingEdge(dut.clk)              # edge 2: value reaches q
    await ReadOnly()
    assert int(dut.q.value) == 0b0101, "q did not follow d after 2 cycles"
