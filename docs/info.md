<!---
This file is used to generate your project datasheet.
-->

## How it works

PinCore is a reprogrammable protocol-emulator I/O processor. Two identical pin engines run small
programs (up to 32 16-bit instructions each) whose instructions set pins, read pins, shift bits and wait
an exact number of clock ticks. UART, SPI and other serial protocols are programs loaded at runtime over a
host SPI interface, so new protocols can be added after fabrication.

Each engine has a fractional clock divider, X/Y registers, input and output shift registers, and 4-word
TX/RX FIFOs to the host. Engines signal each other through 8 shared IRQ flags. Full details:
`docs/architecture.md`, `docs/isa.md` and `docs/host_protocol.md` in the repository.

## How to test

1. Connect a host SPI controller (mode 0, SCK at most clk/8): SCK `ui[0]`, CS_n `ui[1]`, MOSI `ui[2]`,
   MISO `uo[0]`.
2. Read register 0x00 (`05 00 00`): it returns 0x50.
3. Load a program with `WRITE_IMEM`, configure the engine (`WRITE_REG` 0x10–0x17), enable it (`CTRL` = 1),
   and send data with `WRITE_TXF`. Example: the UART TX program in `docs/isa.md` sends bytes on `uo[2]`.

## External hardware

A host microcontroller for the SPI interface (the RP2350 on the demo board). Protocol targets as needed,
for example a USB-UART adapter on `uo[2]` / `ui[3]`.
