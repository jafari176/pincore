# AI tool usage

Disclosure required by the Jane Street Protocol Emulator ASIC Competition. One dated line per substantial
piece of AI-assisted work: what was generated, and how it was verified.

| Date | Tool | What | How verified |
|---|---|---|---|
| 2026-11-28 | Claude Code (Claude Opus 5.5) | Checked the development environment; wrote `scripts/setup_wsl.sh` (WSL toolchain installer); diagnosed the OSS CAD Suite `vvp` / cocotb Python clash | Script run by the author; smoke test of lint, synthesis and cocotb simulation passed |
| 2026-11-28 | Claude Code (Claude Opus 5.5) | M0 placeholder: counter in `src/project.v`, `test/test.py`, `info.yaml` and `docs/info.md` edits | Verilator `-Wall` clean; cocotb test passes locally and in CI; GitHub Actions run 46072888512: GDS, precheck (10/10), gate-level test all pass |
| 2026-11-28 | Claude Code (Claude Opus 5.5) | `docs/ppa.md`: extracted M0 PPA numbers from the flow reports | Numbers copied from `metrics.csv` / `synthesis-stats.txt` of run 46072888512 |
| 2026-12-03 | Claude Code (Claude Opus 5.5) | RTL draft v0: all modules in `src/` (`pc_engine`, `pc_engine_slice`, `pc_host_spi`, `pc_regs`, `pc_fifo`, `pc_clkdiv`, `pc_imem`, `pc_sync`, `pc_defs.vh`, `project.v`), chosen from the CLAUDE.md §6 draft at the author's request | Verilator `-Wall` clean; 5 unit + 8 system cocotb tests pass locally; GDS/precheck/GL test in CI (see `docs/ppa.md`). Author to review every module before M1 freeze |
| 2026-12-03 | Claude Code (Claude Opus 5.5) | Tests and tooling: `test/unit/*`, `test/test.py`, `test/pincore_tb.py` (host SPI driver, UART and SPI target models, programs), `sw/pcasm/isa.py`, `scripts/plot_waves.py`, `scripts/capture_waves.sh`, `unit.yaml` workflow | Tests were run and failures debugged (two were test-model bugs, fixed and re-run). Waveform PNGs checked by hand bit by bit against the expected bytes |
| 2026-12-03 | Claude Code (Claude Opus 5.5) | Docs: `docs/isa.md`, `docs/host_protocol.md`, `docs/architecture.md`, `docs/verification.md`, decisions D4–D9 | Cross-checked against `pc_defs.vh` and the test results |
| 2026-12-04 | Claude Code (Claude Opus 5.5) | `scripts/draw_diagrams.py` and the six `docs/img/diag_*.png` diagrams (block diagram, engine internals, instruction format, host SPI FSM, synchroniser, tool flow) | Each image inspected; field positions and block names checked against `pc_defs.vh`, `docs/isa.md` and the RTL |
| 2026-12-11 | Claude Code (Claude Opus 5.5) | `docs/ppa.md` "RTL draft v0" row and notes, gate-level result in `docs/verification.md` | Numbers copied from the CI run's `metrics.csv` (gds run 47182500763); tests re-run locally: lint clean, 5/5 unit, 8/8 system |
| 2026-12-11 | Claude Code (Claude Opus 5.5) | Synced CI/tooling files with Tiny Tapeout template `3b87b05` (decision D10), updated version pins in `CLAUDE.md`, `scripts/setup_wsl.sh`, `docs/verification.md` | Files diffed against the template; lint, 5/5 unit and 8/8 system tests re-run on cocotb 2.1.0 before pushing; CI re-run on push |
