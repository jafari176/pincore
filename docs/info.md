<!---
This file is used to generate your project datasheet.
-->

## How it works

PinCore is a reprogrammable protocol-emulator I/O processor: serial protocols (UART, SPI, I2C, ...)
run as small programs on pin engines instead of fixed hardware blocks.

**Current state (milestone M0):** the design is a placeholder free-running 8-bit counter on
`uo_out[7:0]`, used to prove the Tiny Tapeout IHP flow end to end. All `uio` pins are inputs.

## How to test

Hold `rst_n` low for a few clock cycles, then release it. `uo_out` counts up by one on every
rising edge of `clk` and wraps from 255 to 0.

## External hardware

None for M0.
