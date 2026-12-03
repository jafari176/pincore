# SPDX-License-Identifier: Apache-2.0
"""Unit tests for PinCore leaf blocks. Run from this folder:  pytest -v

Each test builds one module with Icarus, runs its cocotb test module and
writes a waveform to sim_build/<module>/<module>.fst (open with GTKWave).
"""

from pathlib import Path

import pytest
from cocotb_tools.check_results import get_results
from cocotb_tools.runner import get_runner

HERE = Path(__file__).resolve().parent
SRC = HERE.parents[1] / "src"


def run(top: str, test_module: str, parameters: dict | None = None) -> None:
    runner = get_runner("icarus")
    build_dir = HERE / "sim_build" / top
    runner.build(
        sources=[SRC / f"{top}.v"],
        includes=[SRC],
        hdl_toplevel=top,
        parameters=parameters or {},
        build_dir=build_dir,
        always=True,
        waves=True,
        timescale=("1ns", "1ps"),
    )
    results = runner.test(
        hdl_toplevel=top,
        test_module=test_module,
        build_dir=build_dir,
        test_dir=HERE,
        waves=True,
    )
    n_tests, n_failed = get_results(results)
    assert n_tests > 0 and n_failed == 0, f"{top}: {n_failed} of {n_tests} cocotb tests failed"


def test_sync() -> None:
    run("pc_sync", "unit_sync", {"WIDTH": 4, "RESET_VAL": 0b1010})


def test_fifo() -> None:
    run("pc_fifo", "unit_fifo", {"WIDTH": 8, "DEPTH_LOG2": 2})


def test_clkdiv() -> None:
    run("pc_clkdiv", "unit_clkdiv")


def test_imem() -> None:
    run("pc_imem", "unit_imem")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
