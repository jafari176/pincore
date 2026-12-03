# SPDX-License-Identifier: Apache-2.0
"""pc_clkdiv: tick period for integer and fractional settings."""

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, FallingEdge, ReadOnly, RisingEdge


async def tick_periods(dut, div_int: int, div_frac: int, n_ticks: int) -> list[int]:
    """Enable the divider and return the gaps (in cycles) between n_ticks ticks."""
    await FallingEdge(dut.clk)                 # leave any ReadOnly phase before driving
    dut.enable.value = 0
    dut.div_int.value = div_int
    dut.div_frac.value = div_frac
    await FallingEdge(dut.clk)
    dut.enable.value = 1
    times = []
    cycle = 0
    while len(times) < n_ticks + 1:
        await RisingEdge(dut.clk)
        await ReadOnly()
        cycle += 1
        if dut.tick.value == 1:
            times.append(cycle)
    return [b - a for a, b in zip(times, times[1:])]


async def setup(dut):
    cocotb.start_soon(Clock(dut.clk, 20, unit="ns").start())
    dut.enable.value = 0
    dut.div_int.value = 1
    dut.div_frac.value = 0
    dut.rst_n.value = 0
    await ClockCycles(dut.clk, 2)
    await FallingEdge(dut.clk)
    dut.rst_n.value = 1


@cocotb.test()
async def integer_divides(dut):
    await setup(dut)
    for d in [1, 2, 5, 54]:
        gaps = await tick_periods(dut, d, 0, 20)
        assert set(gaps) == {d}, f"div {d}: periods {sorted(set(gaps))}"


@cocotb.test()
async def fractional_average_is_exact(dut):
    """Over 256 ticks the summed period must be exactly 256*int + frac."""
    await setup(dut)
    for d, f in [(3, 128), (6, 64), (54, 64), (2, 1)]:
        gaps = await tick_periods(dut, d, f, 256)
        assert set(gaps) <= {d, d + 1}, f"{d}+{f}/256: periods {sorted(set(gaps))}"
        assert sum(gaps) == 256 * d + f, f"{d}+{f}/256: sum {sum(gaps)}"


@cocotb.test()
async def zero_means_65536(dut):
    await setup(dut)
    gaps = await tick_periods(dut, 0, 0, 1)
    assert gaps == [65536]
