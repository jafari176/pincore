# PinCore architecture, draft v0

> Status: implemented and tested (RTL draft v0), not frozen until M1. ISA: `docs/isa.md`.
> Host interface: `docs/host_protocol.md`. Decisions and their reasons: `docs/decisions.md`.

## What it is

A reprogrammable protocol-emulator I/O processor. Two identical **pin engines** run tiny programs whose
instructions set pins, read pins, shift bits and wait exact numbers of clock ticks. UART, SPI, I2C and
others are *programs* loaded at runtime over SPI, not fixed hardware blocks.

## Block diagram

```
  ui_in[2:0] ──► pc_sync ──► pc_host_spi ──┬─► imem writes ────────────────┐
  (SCK,CS,MOSI)                  │ MISO     ├─► register writes/reads ─► pc_regs ── enables, restart,
  uo_out[0] ◄────────────────────┘          ├─► TX FIFO writes             │        pin owner, IRQ flags,
                                            └─◄ RX FIFO reads              │        per-engine config
                                                                           ▼
            ┌───────────────────── pc_engine_slice (× 2) ─────────────────────┐
            │  pc_clkdiv ──tick──►┐                                            │
            │  pc_imem[32×16] ────► pc_engine ──► pins_out / pins_dir (16 + 16) │
            │  TX pc_fifo[4×32] ──►  PC X Y      ◄── pins_in (16)              │
            │  RX pc_fifo[4×32] ◄──  OSR ISR     ◄─► IRQ flags (8, shared)     │
            └────────────────────────────────────────────────────────────────┘
                                            │
  ui_in[7:3], uio_in ──► pc_sync ──► pins_in │   pin mux (PIN_OWNER) ──► uio_out, uio_oe, uo_out[7:2]
                                                                    host IRQ ──► uo_out[1]
```

## Modules

| File | Role | Lines | Generic cells* |
|---|---|---|---|
| `project.v` | Top: wiring, input synchronisers, pin mux | 151 | 28 |
| `pc_host_spi.v` | SPI target, command decoder | 203 | 470 |
| `pc_regs.v` | Register file, IRQ flags, status | 134 | 625 |
| `pc_engine_slice.v` | One engine with its divider, imem, FIFOs | 110 | 1 |
| `pc_engine.v` | The engine: decode and execute | 380 | 6,166 (×2) |
| `pc_imem.v` | 32 × 16 instruction memory (flip-flops) | 38 | 1,418 (×2) |
| `pc_fifo.v` | 4 × 32 FIFO (flip-flops) | 67 | 275 (×4) |
| `pc_clkdiv.v` | 16.8 fractional clock divider | 51 | 188 (×2) |
| `pc_sync.v` | 2-flop synchroniser | 43 | 32 |
| `pc_defs.vh` | All encodings (opcodes, commands, registers) | 92 | – |

\* Yosys generic gates from `synth` without flattening, total about 17,800. These are *not* IHP standard
cells; the real cell count, area and timing come from the GDS flow and are recorded in `docs/ppa.md`.
The engine is the largest block (barrel shifters for `IN`/`OUT`, pin-range writes); it is the first place
to optimise if area gets tight.

## Pins

| Pad | Use |
|---|---|
| `ui_in[0..2]` | Host SPI SCK, CS_n, MOSI |
| `ui_in[3..7]` | Engine input pins 8–12 |
| `uo_out[0]` | Host SPI MISO |
| `uo_out[1]` | Host IRQ |
| `uo_out[2..7]` | Engine output pins 8–13 (output only) |
| `uio[0..7]` | Engine pins 0–7, bidirectional; direction from the engine's PINDIRS (open-drain = drive 0, toggle direction) |

Both engines see all input pins. Each output pin is driven by one engine, chosen by the `PIN_OWNER`
register (default: engine 0 for all pins).

## Clocking and reset

- **One clock domain** (`clk`, target 50 MHz). The host SPI is oversampled, not clocked by SCK, so there is
  no clock-domain crossing; the cost is SCK ≤ clk/8.
- **All external inputs** pass through `pc_sync` (2 flops) before any logic uses them.
- **Synchronous active-low reset.** After reset: engines disabled, every `uio` pin an input (`uio_oe = 0`),
  outputs 0, FIFOs empty. Instruction memory is not reset (the engine cannot run until enabled).
- **Engine restart** (`CTRL` bits 5:4) clears one engine's PC, registers and FIFOs but keeps its pins.

## Sizes (draft v0)

| Parameter | Value | Why |
|---|---|---|
| Engines | 2 | Enough for controller + target and TX + RX at once; 4 only if area allows |
| Program memory | 32 × 16 bit per engine | UART TX is 8 words, SPI 11; leaves room for bigger protocols |
| FIFOs | 4 × 32 bit, TX and RX per engine | Covers a 24-bit WS2812 pixel or a 32-bit word per entry |
| IRQ flags | 8, shared | Engine-to-engine and engine-to-host signalling |
| Pin space | 16 entries | 8 bidirectional + 6 output-only + 5 input-only pads |
