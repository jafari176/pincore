# PinCore ISA, draft v0

> **Status: draft v0, implemented and tested, not yet frozen.** It follows the proposal in CLAUDE.md §6.3
> and was implemented ahead of milestone M1 (see `docs/decisions.md` D4). M1 reviews it and may change it.
> The single source of truth for encodings is `src/pc_defs.vh`; `sw/pcasm/isa.py` mirrors it and a test
> checks that the two agree.

## Engine model

Each engine is a tiny processor with:

| State | Width | Purpose |
|---|---|---|
| PC | 5 bit | Address in its own 32-word instruction memory |
| X, Y | 32 bit | Scratch registers / loop counters |
| OSR | 32 bit | Output shift register. `PULL` loads it from the TX FIFO, `OUT` shifts bits out of it |
| ISR | 32 bit | Input shift register. `IN` shifts bits into it, `PUSH` moves it to the RX FIFO |
| OSR / ISR count | 6 bit | Bits shifted since the last PULL / PUSH (saturates at 32) |
| Delay counter | 4 bit | Remaining delay ticks of the last instruction |
| Pin latches | 16 + 16 bit | Output value and direction for the 16-entry pin space |

**Ticks.** The engine only acts on cycles where its clock divider produces a *tick*
(`tick period = DIV_INT + DIV_FRAC/256` system clocks, see `pc_clkdiv`). Each tick it either
counts down a pending delay, or issues the instruction at PC.

**Timing rules (these are what make protocol timing exact):**

1. An instruction with delay `d` takes exactly `1 + d` ticks.
2. A *stalled* instruction (`WAIT` not satisfied, blocking `PULL` on empty TX FIFO, blocking `PUSH` on full
   RX FIFO) is retried every tick and changes nothing, except its side-set value. Its delay starts only once
   it completes.
3. Output pins are registered: a pin written by an instruction changes at the clock edge of the tick on which
   that instruction issues.
4. Input pins pass through a 2-flop synchroniser: the engine sees a pad change 2–3 system clocks later.
5. After the engine is enabled, the first tick arrives one system clock later.

## Instruction word

![Instruction word and operand fields](img/diag_instr.png)

```
 15    12 11      8 7               0
+--------+---------+-----------------+
| opcode |  delay  |     operand     |
+--------+---------+-----------------+
            |
            +-- if SIDESET_EN: bit 11 = side-set value, bits 10:8 = delay (0-7)
```

## Locations (shared 3-bit code)

| Code | Name | As source (IN, MOV) | As destination (OUT, MOV, SET) |
|---|---|---|---|
| 0 | PINS | Input pins, rotated so `IN_BASE` is bit 0 | OUT/MOV: `OUT_COUNT` pins from `OUT_BASE`; SET: `SET_COUNT` pins from `SET_BASE` |
| 1 | X | X | X |
| 2 | Y | Y | Y |
| 3 | NULL | all zeros | discard |
| 4 | PINDIRS | (reads 0) | pin directions, same pin range as PINS (1 = output) |
| 5 | PC | (reads 0) | jump to the low 5 bits (OUT, MOV) |
| 6 | ISR | ISR | ISR (OUT: count = n; MOV: count = 0) |
| 7 | OSR | OSR | OSR (MOV, count = 0) |

## Opcodes

| Op | Name | Operand | Behaviour |
|---|---|---|---|
| 0 | `NOP` | – | Nothing (useful with a delay) |
| 1 | `JMP cond, addr` | [7:5] cond, [4:0] addr | Jump if the condition holds, else PC+1 |
| 2 | `WAIT pol, src, idx` | [7] pol, [6:5] src, [4:0] idx | Stall until the source equals `pol` |
| 3 | `IN src, n` | [7:5] src, [4:0] n (0 = 32) | Shift n bits of `src` into ISR |
| 4 | `OUT dst, n` | [7:5] dst, [4:0] n (0 = 32) | Shift n bits out of OSR into `dst` |
| 5 | `PUSH block` | [0] block | ISR → RX FIFO, then ISR = 0. Full: stall if block, else do nothing |
| 6 | `PULL block` | [0] block | TX FIFO → OSR. Empty: stall if block, else OSR = X |
| 7 | `MOV dst, op, src` | [7:5] dst, [4:3] op, [2:0] src | `dst = op(src)`; op 0 = copy, 1 = invert, 2 = bit-reverse |
| 8 | `IRQ set/clr, idx` | [6] 1 = clear, [2:0] idx | Set or clear one of the 8 shared IRQ flags |
| 9 | `SET dst, imm5` | [7:5] dst, [4:0] imm | Write a 5-bit constant to PINS, X, Y or PINDIRS |
| 10–15 | reserved | – | Executed as `NOP`. Kept free for the M6 assist instructions (`CRC`, `MATCH`, `TSTAMP`) |

**JMP conditions** `[7:5]`: 0 always · 1 `!X` (X = 0) · 2 `X--` (X ≠ 0, then X = X−1 either way) ·
3 `!Y` · 4 `Y--` · 5 `X!=Y` · 6 `PIN` (input pin `JMP_PIN` is 1) · 7 `!OSRE` (OSR count < `PULL_THRESH`).

**WAIT sources** `[6:5]`: 0 `GPIO` (absolute input pin idx) · 1 `PIN` (input pin `IN_BASE + idx`) ·
2 `IRQ` (flag idx; a `WAIT 1 IRQ` clears the flag when it completes, so one event wakes one waiter).

**Shifting.** `OUT_SHIFT_RIGHT = 1`: `OUT` takes the low n bits and shifts OSR right (LSB first, UART).
`= 0`: takes the top n bits and shifts left (MSB first, SPI). `IN_SHIFT_RIGHT = 1`: new bits enter at the
MSB end (an 8-bit LSB-first byte ends up in ISR[31:24]); `= 0`: new bits enter at the LSB end.

**Side-set.** With `SIDESET_EN`, bit 11 of *every* instruction drives pin `SIDESET_PIN` when it issues,
even when it stalls, and it wins over an `OUT`/`SET`/`MOV` to the same pin. This is how SPI drives SCK in
the same instruction that moves data.

## Per-engine configuration

8 registers per engine (engine 0 at `0x10`, engine 1 at `0x20`); see `docs/host_protocol.md`.

| Offset | Field |
|---|---|
| 0, 1 | `DIV_INT` (16 bit, 0 = 65536) |
| 2 | `DIV_FRAC` (/256) |
| 3 | [3:0] `OUT_BASE`, [7:4] `OUT_COUNT` (0–8) |
| 4 | [3:0] `SET_BASE`, [7:4] `SET_COUNT` (0–5) |
| 5 | [3:0] `IN_BASE`, [7:4] `JMP_PIN` |
| 6 | [3:0] `SIDESET_PIN`, [4] `SIDESET_EN`, [5] `OUT_SHIFT_RIGHT`, [6] `IN_SHIFT_RIGHT` |
| 7 | [4:0] `PULL_THRESH` (0 = 32) |
| 8 | read-only: [4:0] PC, [7] stalled |

## Worked example: UART TX, 8N1

Divider set for 8 ticks per bit (`50 MHz / (8 × 115200) = 54.25` → `DIV_INT = 54, DIV_FRAC = 64`).
OUT and SET both target pin 8 (`uo_out[2]`), `OUT_SHIFT_RIGHT = 1`.

| Addr | Instruction | Ticks | Why |
|---|---|---|---|
| 0 | `SET PINS, 1` | 1 | Line idles high |
| 1 | `PULL block` | 1 (+ stall) | Wait for a byte; line stays high meanwhile |
| 2 | `SET PINS, 0 [6]` | 7 | Start bit… |
| 3 | `SET X, 7` | 1 | …7 + 1 = 8 ticks low |
| 4 | `OUT PINS, 1 [6]` | 7 | Data bit… |
| 5 | `JMP X--, 4` | 1 | …7 + 1 = 8 ticks per bit, 8 times |
| 6 | `SET PINS, 1 [5]` | 6 | Stop bit… |
| 7 | `JMP 1` | 1 | …6 + 1 + PULL 1 = 8 ticks |

Every bit is exactly 8 ticks. The waveform `docs/img/wave_uart_tx.png` shows this program sending 'H'.
More programs (UART RX, SPI mode 0, the self-check) are in `test/pincore_tb.py`.
