# Verification

> Status at RTL draft v0 (2026-12-03). Results below were produced locally with Icarus Verilog 12.0,
> cocotb 2.0.1, Verilator 5.055; CI runs the same tests on every push.
> Re-run 2026-12-11 on Ubuntu 26.04 with Icarus Verilog 12.0, cocotb 2.1.0 (the new template pin, D10),
> Verilator 5.032: identical results.

## Strategy

1. **Lint** every RTL change with `verilator --lint-only -Wall` (no waivers except `DECLFILENAME` on
   `project.v`, whose name the template fixes).
2. **Unit tests** for each leaf block, in isolation (`test/unit/`).
3. **System tests through the pins only** (`test/test.py`): a Python host model loads programs over the real
   SPI pins, the engines run them, and *independent* Python protocol models (UART decoder/encoder, SPI target)
   check what appears on the pads. Because they never look inside the chip, the same tests run on the
   gate-level netlist (`GATES=yes`, done by the `gl_test` CI job).
4. **Self-checking programs**: the ISA test computes results on the engine and returns them through the RX
   FIFO, so the host can compare them with expected values.
5. Still to do (M3+): Python ISS as a golden model and RTL-vs-ISS differential random testing; formal
   properties with SymbiYosys; I2C and SPI modes 1–3.

## Unit tests (`cd test/unit && python -m pytest -v`)

| Test | Checks | Result |
|---|---|---|
| `test_sync` | Reset value, exactly 2 cycles of latency | pass |
| `test_fifo` | Empty/full/count flags, first-word fall-through order, write-when-full and read-when-empty ignored, clear; 600 random cycles against a Python deque model | pass |
| `test_clkdiv` | Integer periods 1, 2, 5, 54; fractional settings sum to exactly 256·int + frac over 256 ticks; 0 = 65536 | pass |
| `test_imem` | 32 random words written, every address read back | pass |
| `test_isa_sync` | Every `` `define `` in `pc_defs.vh` equals the value in `sw/pcasm/isa.py`, and vice versa | pass |

## System tests (`cd test && make`)

| Test | What it proves | Result |
|---|---|---|
| `test_reset_and_registers` | `uio_oe = 0` and outputs 0 after reset; chip ID/version; STATUS; config registers read back | pass |
| `test_isa_selfcheck` | MOV (copy/invert/bit-reverse), JMP `X!=Y`, `X--`, `!OSRE`, OUT/IN both shift directions, blocking PUSH on a full FIFO, PULL, IRQ set + WAIT IRQ clears the flag; PC parks at the expected address | pass |
| `test_uart_tx_two_baud_rates` | UART TX program at 115200 (divider 54.25) and 1 Mbaud (6.25), decoded by an independent UART model | pass |
| `test_uart_rx` | UART RX program samples mid-bit; three bytes come back through the RX FIFO | pass |
| `test_spi_controller_mode0` | SPI controller with side-set SCK; target model receives 0xA5, 0x3C; controller reads back 0x5A, 0xC3 | pass |
| `test_pins_and_owner` | SET PINDIRS/PINS on `uio`; PIN_OWNER moves pin 0 to engine 1 | pass |
| `test_two_engines_irq` | Engine 0 raises IRQ 0 and 7; engine 1 wakes on IRQ 0 and toggles a pin; host IRQ pad follows IRQ 7 and clears on W1C | pass |
| `test_reprogram_uart_then_spi` | The same engine runs UART, is stopped, reloaded over SPI, and runs SPI | pass |

Total: **8/8 system, 5/5 unit**. Gate-level: **8/8 system tests pass** on the routed netlist (`gl_test` job,
commit `25e88fd`; timing and area in `docs/ppa.md`).

## Waveforms

`scripts/capture_waves.sh` runs each system test on its own, keeps `test/waves/<test>.fst` (open with
GTKWave) and draws timing diagrams into `docs/img/`:

| Image | Shows |
|---|---|
| `wave_host_read_id.png` | Host SPI `READ_REG 0x00` returning 0x50, 0x01 on MISO |
| `wave_uart_tx.png` | 'H' at 1 Mbaud: start, 8 data bits LSB first, stop; PC, X and OSR stepping |
| `wave_uart_rx.png` | 'P' sampled mid-bit into the ISR and pushed |
| `wave_spi_mode0.png` | CS, SCK (side-set), MOSI 0xA5, MISO 0x5A, ISR filling |
| `wave_two_engines_irq.png` | Engine 0 sets IRQ flags, engine 1 wakes, host IRQ rises |
| `wave_reprogram.png` | Whole reprogram demo: load UART, send, reload, SPI |

## Known gaps

- No golden model (ISS) yet, so engine behaviour is checked only by directed tests.
- SPI tested in mode 0 only; I2C, open-drain and clock stretching not yet tested.
- Host SPI tested at SCK = clk/12 only; the clk/8 limit is by design, not yet tested at the edge.
- Timing of the real netlist: see `docs/ppa.md` after the GDS run.
