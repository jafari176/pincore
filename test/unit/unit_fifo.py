# SPDX-License-Identifier: Apache-2.0
"""pc_fifo (WIDTH=8, depth 4): flags, order, overflow/underflow, clear, random vs model."""

import random
from collections import deque

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, FallingEdge, ReadOnly

DEPTH = 4


async def setup(dut):
    cocotb.start_soon(Clock(dut.clk, 20, unit="ns").start())
    dut.wr_en.value = 0
    dut.rd_en.value = 0
    dut.clear.value = 0
    dut.wr_data.value = 0
    dut.rst_n.value = 0
    await ClockCycles(dut.clk, 2)
    await FallingEdge(dut.clk)
    dut.rst_n.value = 1


async def step(dut, wr=None, rd=False, clear=False):
    """Drive one cycle (inputs change on the falling edge)."""
    dut.wr_en.value = int(wr is not None)
    dut.wr_data.value = wr or 0
    dut.rd_en.value = int(rd)
    dut.clear.value = int(clear)
    await FallingEdge(dut.clk)
    dut.wr_en.value = 0
    dut.rd_en.value = 0
    dut.clear.value = 0


@cocotb.test()
async def fill_drain_and_flags(dut):
    await setup(dut)
    await ReadOnly()
    assert dut.empty.value == 1 and dut.full.value == 0 and int(dut.count.value) == 0
    await FallingEdge(dut.clk)

    for v in [0x11, 0x22, 0x33, 0x44]:
        await step(dut, wr=v)
    await ReadOnly()
    assert dut.full.value == 1 and int(dut.count.value) == DEPTH
    await FallingEdge(dut.clk)

    await step(dut, wr=0x55)                       # write while full: ignored
    await ReadOnly()
    assert int(dut.count.value) == DEPTH
    await FallingEdge(dut.clk)

    for v in [0x11, 0x22, 0x33, 0x44]:            # first-word fall-through order
        await ReadOnly()
        assert int(dut.rd_data.value) == v
        await FallingEdge(dut.clk)
        await step(dut, rd=True)
    await ReadOnly()
    assert dut.empty.value == 1
    await FallingEdge(dut.clk)

    await step(dut, rd=True)                       # read while empty: ignored
    await ReadOnly()
    assert dut.empty.value == 1 and int(dut.count.value) == 0


@cocotb.test()
async def clear_flushes(dut):
    await setup(dut)
    for v in [1, 2, 3]:
        await step(dut, wr=v)
    await step(dut, clear=True)
    await ReadOnly()
    assert dut.empty.value == 1 and int(dut.count.value) == 0


@cocotb.test()
async def random_against_model(dut):
    await setup(dut)
    rng = random.Random(176)
    model: deque[int] = deque()
    for _ in range(600):
        wr = rng.randrange(256) if rng.random() < 0.55 else None
        rd = rng.random() < 0.5
        await ReadOnly()
        assert bool(dut.empty.value) == (len(model) == 0)
        assert bool(dut.full.value) == (len(model) == DEPTH)
        assert int(dut.count.value) == len(model)
        if model:
            assert int(dut.rd_data.value) == model[0]
        # model the same cycle: write uses the full flag before the read
        will_rd = rd and len(model) > 0
        will_wr = wr is not None and len(model) < DEPTH
        await FallingEdge(dut.clk)
        await step(dut, wr=wr, rd=rd)
        if will_rd:
            model.popleft()
        if will_wr:
            model.append(wr)
