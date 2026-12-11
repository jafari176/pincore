# Host protocol, draft v0

> Status: draft v0, implemented in `src/pc_host_spi.v` and `src/pc_regs.v`, tested by `test/test.py`.
> Not frozen until M1. Codes are defined in `src/pc_defs.vh`.

## Physical layer

| Signal | Pad | Direction |
|---|---|---|
| SCK | `ui_in[0]` | host → chip |
| CS_n | `ui_in[1]` | host → chip |
| MOSI | `ui_in[2]` | host → chip |
| MISO | `uo_out[0]` | chip → host (0 while CS_n is high) |
| IRQ | `uo_out[1]` | chip → host, high while `IRQ_FLAGS & IRQ_MASK` ≠ 0 |

SPI **mode 0** (clock idles low, data sampled on the rising edge), **MSB first**, 8-bit bytes.
The chip samples SCK with its own clock after a 2-flop synchroniser, so each SCK half period must last
**at least 4 system clocks**: SCK ≤ clk/8, about **6 MHz at 50 MHz**. (The tests use clk/12.)

## Transactions

![Host SPI command state machine](img/diag_host_fsm.png)

A transaction is: CS_n low, **command byte**, **argument byte**, data bytes, CS_n high. Raising CS_n
always resets the interface, so a broken transaction cannot leave it in a bad state.

| Code | Command | Argument | Data |
|---|---|---|---|
| `0x01` | `WRITE_IMEM` | `E00AAAAA`: engine E, start address A | 16-bit words, high byte first; address auto-increments |
| `0x02` | `WRITE_REG` | register address | bytes; address auto-increments |
| `0x03` | `WRITE_TXF` | engine (bit 0) | 32-bit words, MSB first; each 4th byte pushes a word |
| `0x04` | `READ_RXF` | engine (bit 0) | read 4 bytes: one RX word, MSB first (0 if the FIFO was empty) |
| `0x05` | `READ_REG` | register address | read bytes; address auto-increments |

During `READ_*`, the host sends dummy bytes and the reply comes back on MISO in the same byte slots.
Unknown commands are ignored until CS_n goes high.

## Register map

| Addr | Name | Access | Content |
|---|---|---|---|
| `0x00` | `CHIP_ID` | R | `0x50` ('P') |
| `0x01` | `VERSION` | R | `0x01` (draft v0) |
| `0x02` | `CTRL` | R/W | [1:0] engine enable; [5:4] engine restart (write 1, self-clearing: clears PC, registers, FIFOs) |
| `0x03` | `STATUS` | R | per engine e, bits 4e+0..3: TX full, TX empty, RX full, RX empty |
| `0x04` | `OWNER_LO` | R/W | pin 7..0 owner (1 = engine 1 drives that pin) |
| `0x05` | `OWNER_HI` | R/W | pin 15..8 owner |
| `0x06` | `IRQ` | R / W1C | IRQ flags; writing 1 clears that flag |
| `0x07` | `IRQ_MASK` | R/W | flags that drive the IRQ pad |
| `0x10`–`0x17` | `E0_CFG` | R/W | engine 0 configuration (layout in `docs/isa.md`) |
| `0x18` | `E0_STATE` | R | [4:0] PC, [7] stalled |
| `0x20`–`0x27` | `E1_CFG` | R/W | engine 1 configuration |
| `0x28` | `E1_STATE` | R | [4:0] PC, [7] stalled |

Reset values: everything 0, except `DIV_INT` = 1 for both engines. Engines are disabled after reset.

## Typical session

```
02 02 00            WRITE_REG CTRL = 0            (engines off)
01 00 90 01 60 01 … WRITE_IMEM engine 0 @ 0       (SET PINS,1 = 0x9001; PULL = 0x6001; ...)
02 10 36 00 40 18 … WRITE_REG E0_CFG ...          (divider 54.25, pins, shift)
02 02 01            WRITE_REG CTRL = 1            (engine 0 on)
03 00 00 00 00 48   WRITE_TXF engine 0, word 0x48 ('H')
05 03 00            READ_REG STATUS               (check RX empty bit before reading)
04 00 00 00 00 00   READ_RXF engine 0
```
