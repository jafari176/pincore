# PPA: power, performance, area

One row per milestone, taken from the Tiny Tapeout GDS action reports (`tt_submission/stats/metrics.csv`,
`synthesis-stats.txt`). Clock target: 50 MHz (20 ns period).

**How to read these numbers**
- **Setup slack (WNS):** how much of the 20 ns clock period is left over on the slowest path. Positive means
  timing is met. The *slow* corner (1.08 V, 125 °C) is the worst case for setup.
- **Hold slack:** margin against data changing too soon after the clock edge. The *fast* corner (1.32 V, −40 °C)
  is the worst case for hold.
- **Utilisation:** fraction of the core area occupied by logic cells (excluding filler). CLAUDE.md §5 asks for
  ≥ 30 % headroom, i.e. utilisation ≤ about 70 %.

## Flow and PDK

| Item | Value |
|---|---|
| Flow | LibreLane 3.1.0.dev4 via `TinyTapeout/tt-gds-action@ttihp27a` |
| PDK | `ihp-sg13cmos5l`, IHP-Open-PDK commit `89d42ee6d2fd9b50b86a1aada6fee6673c3e6008` |
| Tiles | 8x4, die area 1.225 mm² (core 1.208 mm²) |

## Results per milestone

| Milestone | Commit | Synth cells (area µm²) | P&R std cells | Utilisation | Setup WNS (slow) | Hold WNS (fast) | Violations (setup/hold/slew/cap) | Total power | DRC / LVS / antenna |
|---|---|---|---|---|---|---|---|---|---|
| M0 counter | `af90206` | 58 (822) | 77 | 0.10 % | +14.66 ns | +0.20 ns | 0 / 0 / 0 / 0 | 126 µW | 0 / 0 / 0 |
| RTL draft v0 | `25e88fd` | not in saved metrics | 23,694 (365,221 µm²) | 30.2 % | +2.05 ns | +0.07 ns | 0 / 0 / **2** / 0 | 9.67 mW | 0 / 0 / 0 |

### M0 notes

- Setup slack per corner: slow +14.66 ns, typical +15.08 ns, fast +15.30 ns. The slowest path uses about
  5.3 ns of the 20 ns period. Hold slack per corner: fast +0.20 ns, typical +0.43 ns, slow +0.82 ns.
- P&R adds 19 cells to the 58 synthesised ones: 16 timing-repair buffers, 3 clock-tree buffers.
- Total instances are 95,424, almost all filler/decap/tap cells that cover the empty area.
- Power split: leakage 75 µW, internal 44 µW, switching 6.5 µW. Leakage dominates because the logic is tiny;
  it most likely comes from the filler/decap cells, not the counter (not yet checked per cell).
- Precheck: all 10 checks pass (KLayout DRC, pin, boundary, layer, cell name, Verilog syntax, ...).
  Gate-level test: pass.
- Run: https://github.com/jafari176/pincore/actions/runs/46072888512

### RTL draft v0 notes

Full design: two engines, host SPI, register file (commit `25e88fd`, branch `rtl-draft-v0`).

- **Timing is met at 50 MHz in all three corners.** Setup slack: slow +2.05 ns, typical +8.60 ns,
  fast +12.55 ns. The slowest path takes about 17.95 ns of the 20 ns period, so the slow-corner limit is
  about 1 / 17.95 ns ≈ 55.7 MHz. Hold slack: fast +0.07 ns, typical +0.30 ns, slow +0.65 ns.
- **Hold margin is thin** (+0.07 ns). The flow inserted 2,372 hold buffers to reach it. A hold buffer is a
  delay cell added on a too-short path so data does not change before the next flip-flop has captured it.
  Many of them are likely caused by clock skew between flip-flops (worst hold skew −0.57 ns, slow corner);
  not yet analysed per path.
- **2 max-slew violations, slow corner only.** Slew is how long a signal takes to rise or fall. The cell
  library sets a maximum; slower edges add delay and power. Precheck does not check this and passed, but
  the two nets must be found and fixed before M5 sign-off.
- **Area:** 30.2 % utilisation, so about 70 % headroom (CLAUDE.md §5 asks for ≥ 30 %). Cell mix: 2,316
  flip-flops, 14,097 combinational cells, 3,740 timing-repair buffers (incl. the 2,372 hold buffers), 393 clock
  buffers + 11 clock inverters, 118 antenna cells. With 79,536 filler/decap/tap cells the total is 103,230
  instances. The headroom leaves room to evaluate 4 engines (decision D5).
- **Power (flow estimate, default switching activity):** internal 7.98 mW, switching 1.64 mW,
  leakage 0.05 mW, total 9.67 mW. Internal power dominates, most likely from the 2,316 flip-flops being
  clocked every cycle (not yet checked per cell). Worst IR drop 0.23 mV.
- **Sign-off:** routing DRC 0, Magic DRC 0, LVS clean (0 errors), antenna 0. Precheck: all 10 checks pass.
  Gate-level test: 8/8 system tests pass on the routed netlist.
- Runs: gds https://github.com/jafari176/pincore/actions/runs/47182500763 ·
  test https://github.com/jafari176/pincore/actions/runs/47182500897
