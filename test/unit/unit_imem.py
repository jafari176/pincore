# SPDX-License-Identifier: Apache-2.0
"""pc_imem: every word written can be read back at its address."""

import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, ReadOnly, Timer


@cocotb.test()
async def write_then_read_all(dut):
    cocotb.start_soon(Clock(dut.clk, 20, unit="ns").start())
    rng = random.Random(5)
    words = [rng.randrange(1 << 16) for _ in range(32)]
    dut.we.value = 0
    dut.raddr.value = 0
    await FallingEdge(dut.clk)
    for addr, w in enumerate(words):
        dut.we.value = 1
        dut.waddr.value = addr
        dut.wdata.value = w
        await FallingEdge(dut.clk)
    dut.we.value = 0
    for addr, w in enumerate(words):
        dut.raddr.value = addr
        await Timer(1, unit="ns")              # read is combinational
        await ReadOnly()
        assert int(dut.rdata.value) == w, f"addr {addr}"
        await Timer(1, unit="ns")
