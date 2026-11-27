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
