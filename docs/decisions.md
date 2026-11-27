# Design decisions

Each entry: date, decision, alternatives considered, why. Newest last.

## D1 (2026-11-28): Develop in WSL2 Ubuntu 24.04, installed on D:

- **Decision:** all tools run inside WSL2 Ubuntu 24.04; the distro's disk image lives on D: and the
  repo lives in the Linux filesystem (`~/pincore`), not under `/mnt/d`.
- **Alternatives:** native Windows tools; the IIC-OSIC-TOOLS Docker image.
- **Why:** the open-source EDA tools and Tiny Tapeout's CI are Linux-first. C: had only about 7 GB free
  and the Docker image is about 20 GB. Files under `/mnt/*` are slow to access from WSL, so the repo
  lives on the Linux side.

## D2 (2026-11-28): cocotb uses Ubuntu's Icarus Verilog (apt, 12.0), not OSS CAD Suite's

- **Decision:** cocotb simulations use `/usr/bin/iverilog`. OSS CAD Suite (pinned 2026-11-27) supplies
  Yosys, Verilator, SymbiYosys and GTKWave, and is appended to `PATH` so the apt tools win.
- **Alternatives:** use the suite's own Python and bundled cocotb (2.1 dev build), via its `environment`
  script.
- **Why:** the suite's `vvp` wrapper forces its bundled Python 3.11, so cocotb installed in our venv fails
  with `No module named 'pygpi'`. Tiny Tapeout's CI (`.github/workflows/test.yaml`) also uses apt
  `iverilog` with cocotb 2.0.1, so local results match CI.

## D3 (2026-11-28): M0 is a plain counter in 8x4 tiles

- **Decision:** the first hardened design is an 8-bit counter on `uo_out`, all `uio` pins inputs, with
  `tiles: "8x4"` and `clock_hz: 50000000` already set to the final values.
- **Why:** it proves the whole flow (GDS, precheck, gate-level test) with the real top-module name and
  tile size before any PinCore RTL exists, so later failures can be blamed on the design and not the setup.
