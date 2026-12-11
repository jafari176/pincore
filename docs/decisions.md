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

## D4 (2026-12-03): Implement the draft ISA (v0) before the M1 freeze

- **Decision:** write all core RTL now against the CLAUDE.md §6 draft, label it "draft v0"
  (`VERSION` register = 0x01), and review it in M1 instead of designing on paper first.
- **Alternatives:** freeze the ISA on paper in M1, then write RTL in M2 (the original plan).
- **Why:** Ali needed working, tested RTL to show his professor on 4 Dec. Writing it first also gives M1
  real data (area, timing, which instructions the protocols actually used) to decide with.
  Every choice below is open for change in M1.

## D5 (2026-12-03): Two engines, 32 × 16 instruction memory, 4 × 32 FIFOs

- **Why:** two engines are enough for controller + target or TX + RX at once (concurrency is a judging
  point). 32 instructions hold every program written so far (largest: 28, the self-check). 4-deep FIFOs
  let the host stay ahead of a UART without large area. All memories are flip-flops (CLAUDE.md §5.4).
- **Revisit:** 4 engines only if the GDS area report leaves room.

## D6 (2026-12-03): One 3-bit "location" code for IN, OUT, MOV and SET

- **Decision:** PINS, X, Y, NULL, PINDIRS, PC, ISR, OSR share codes 0–7 in every instruction.
- **Why:** one table to learn and decode instead of four; the decoder reuses one `read_loc` function.

## D7 (2026-12-03): 16-entry engine pin space with a PIN_OWNER register

- **Decision:** engine pins 0–7 = `uio` (bidirectional), 8–13 = `uo_out[2..7]` (output),
  8–12 = `ui_in[3..7]` (input). Each output pin is driven by the engine its PIN_OWNER bit selects.
- **Alternatives:** fixed pins per engine; OR-ing both engines' outputs.
- **Why:** any program can use any pin, and two engines never fight over a pin. Cost: input pin *n* and
  output pin *n* are different pads for n = 8–13; this is documented in `project.v` and `docs/architecture.md`.

## D8 (2026-12-03): Host SPI is oversampled in the system clock domain

- **Decision:** synchronise SCK/CS_n/MOSI with `pc_sync` and detect SCK edges with `clk`.
- **Alternatives:** clock the SPI shift register directly with SCK (a second clock domain).
- **Why:** keeps the whole chip in one clock domain (CLAUDE.md §5.1), so no clock-domain-crossing logic and
  simpler timing sign-off. Cost: SCK must be ≤ clk/8 (about 6 MHz at 50 MHz), plenty for loading programs.

## D9 (2026-12-03): Small behaviour rules chosen to keep programs predictable

- IRQ flags: if a set and a clear land in the same cycle, **the set wins**, so no event is lost.
- `WAIT 1 IRQ n` clears flag n when it completes: one event wakes one waiter.
- Side-set is driven even while an instruction stalls, and wins over OUT/SET/MOV to the same pin
  (needed so SPI's clock is defined during a stalled PULL).
- Non-blocking `PULL` on an empty FIFO copies X into OSR; non-blocking `PUSH` on a full FIFO does nothing.
- Instruction memory has no reset (saves about 1,000 reset gates); engines are disabled after reset, so
  unloaded memory is never executed.
- Opcodes 10–15 execute as NOP and are reserved for the M6 assist instructions.

## D10 (2026-12-11): Sync CI and tooling with the Tiny Tapeout template (`3b87b05`)

- **Decision:** take the template's 3 Dec 2026 update ("update CI and tooling for ttihp27a"): GitHub runners
  `ubuntu-26.04`, `actions/checkout@v7`, `actions/setup-python@v7`, `test-summary@v2.6`, **cocotb 2.1.0**,
  LibreLane `3.1.0.dev8` in the dev container, and the PDK named in the docs workflow. Our own `unit.yaml`
  follows the same runner and action versions. Our edits to `test/tb.v` and `test/Makefile` (top module,
  source list) are kept.
- **Alternatives:** stay on the versions copied from the template in November.
- **Why:** the hardening flow itself does not change (`tt-gds-action@ttihp27a`, same tag), so GDS results stay
  comparable. Following the template keeps our CI on versions Tiny Tapeout supports and tests. cocotb 2.1.0
  also installs on Python 3.14 (Ubuntu 26.04), where 2.0.1 fails to build, so local runs and CI use the same
  version (reproducibility, SMACD). Checked before the change: lint clean, 5/5 unit and 8/8 system tests pass
  on cocotb 2.1.0.
- **Supersedes** the cocotb version in D2; the apt-Icarus part of D2 still holds.
