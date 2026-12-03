// SPDX-License-Identifier: Apache-2.0
//
// pc_defs.vh: every PinCore encoding constant in one place (ISA draft v0).
// Mirrored by sw/pcasm/isa.py; test/unit/test_isa_sync.py checks they agree.
//
// Instruction word (16 bits):
//   [15:12] opcode
//   [11:8]  delay: extra engine ticks to wait after the instruction completes.
//           If side-set is enabled for the engine: [11] = side-set pin value,
//           [10:8] = delay (0-7).
//   [7:0]   operand (meaning depends on the opcode, see docs/isa.md)

`ifndef PC_DEFS_VH
`define PC_DEFS_VH

// ---- Opcodes [15:12] ----
`define PC_OP_NOP   4'd0
`define PC_OP_JMP   4'd1   // operand: [7:5] condition, [4:0] target address
`define PC_OP_WAIT  4'd2   // operand: [7] polarity, [6:5] source, [4:0] index
`define PC_OP_IN    4'd3   // operand: [7:5] source location, [4:0] bit count (0 = 32)
`define PC_OP_OUT   4'd4   // operand: [7:5] destination location, [4:0] bit count (0 = 32)
`define PC_OP_PUSH  4'd5   // operand: [0] block when RX FIFO full
`define PC_OP_PULL  4'd6   // operand: [0] block when TX FIFO empty
`define PC_OP_MOV   4'd7   // operand: [7:5] destination, [4:3] operation, [2:0] source
`define PC_OP_IRQ   4'd8   // operand: [6] 1 = clear / 0 = set, [2:0] flag index
`define PC_OP_SET   4'd9   // operand: [7:5] destination location, [4:0] immediate
// 10..15 reserved for the M6 assist instructions (CRC, MATCH, TSTAMP); executed as NOP.

// ---- Locations: one shared 3-bit code for IN / OUT / MOV / SET operands ----
`define PC_LOC_PINS    3'd0
`define PC_LOC_X       3'd1
`define PC_LOC_Y       3'd2
`define PC_LOC_NULL    3'd3
`define PC_LOC_PINDIRS 3'd4
`define PC_LOC_PC      3'd5
`define PC_LOC_ISR     3'd6
`define PC_LOC_OSR     3'd7

// ---- JMP conditions [7:5] ----
`define PC_JMP_ALWAYS   3'd0
`define PC_JMP_NOT_X    3'd1   // X == 0
`define PC_JMP_X_DEC    3'd2   // X != 0, then X = X - 1 (decrement happens either way)
`define PC_JMP_NOT_Y    3'd3   // Y == 0
`define PC_JMP_Y_DEC    3'd4   // Y != 0, then Y = Y - 1
`define PC_JMP_X_NE_Y   3'd5   // X != Y
`define PC_JMP_PIN      3'd6   // input pin selected by JMP_PIN is 1
`define PC_JMP_NOT_OSRE 3'd7   // OSR not empty (shift count < pull threshold)

// ---- WAIT sources [6:5] ----
`define PC_WAIT_GPIO 2'd0      // absolute input pin index
`define PC_WAIT_PIN  2'd1      // input pin index relative to IN_BASE
`define PC_WAIT_IRQ  2'd2      // IRQ flag (cleared when a WAIT for 1 completes)

// ---- MOV operations [4:3] ----
`define PC_MOV_NONE 2'd0
`define PC_MOV_INV  2'd1       // bitwise invert
`define PC_MOV_REV  2'd2       // bit reverse

// ---- Host SPI commands (first byte of a transaction) ----
`define PC_CMD_WRITE_IMEM 8'h01  // [E00AAAAA] then 16-bit words (hi, lo), address auto-increments
`define PC_CMD_WRITE_REG  8'h02  // [addr] then data bytes, address auto-increments
`define PC_CMD_WRITE_TXF  8'h03  // [engine] then 32-bit words, MSB first
`define PC_CMD_READ_RXF   8'h04  // [engine] then read 4 bytes, MSB first (0 if empty)
`define PC_CMD_READ_REG   8'h05  // [addr] then read bytes, address auto-increments

// ---- Register map (8-bit registers) ----
`define PC_REG_CHIP_ID   8'h00  // RO, reads PC_CHIP_ID
`define PC_REG_VERSION   8'h01  // RO, reads PC_VERSION
`define PC_REG_CTRL      8'h02  // [1:0] engine enable, [5:4] engine restart (write 1, self-clearing)
`define PC_REG_STATUS    8'h03  // RO, per engine e: bit 4e+0 tx_full, +1 tx_empty, +2 rx_full, +3 rx_empty
`define PC_REG_OWNER_LO  8'h04  // pin owner, pins 7..0 (1 = engine 1 drives the pin)
`define PC_REG_OWNER_HI  8'h05  // pin owner, pins 15..8
`define PC_REG_IRQ       8'h06  // read: IRQ flags; write: 1 clears that flag
`define PC_REG_IRQ_MASK  8'h07  // flags that drive the host IRQ output
`define PC_REG_E0_BASE   8'h10  // engine 0 config block (offsets below)
`define PC_REG_E1_BASE   8'h20  // engine 1 config block

// Engine config block offsets
`define PC_ECFG_DIV_LO   4'd0   // clock divider integer part, low byte
`define PC_ECFG_DIV_HI   4'd1   // clock divider integer part, high byte (0 means 65536)
`define PC_ECFG_DIV_FRAC 4'd2   // clock divider fractional part (/256)
`define PC_ECFG_OUT      4'd3   // [3:0] OUT_BASE, [7:4] OUT_COUNT (0-8)
`define PC_ECFG_SET      4'd4   // [3:0] SET_BASE, [7:4] SET_COUNT (0-5)
`define PC_ECFG_IN       4'd5   // [3:0] IN_BASE,  [7:4] JMP_PIN
`define PC_ECFG_SIDE     4'd6   // [3:0] SIDESET_PIN, [4] SIDESET_EN, [5] OUT_SHIFT_RIGHT, [6] IN_SHIFT_RIGHT
`define PC_ECFG_PULL     4'd7   // [4:0] PULL_THRESH (0 = 32), used by JMP !OSRE
`define PC_ECFG_STATE    4'd8   // RO: [4:0] PC, [7] stalled

`define PC_CHIP_ID 8'h50        // ASCII 'P'
`define PC_VERSION 8'h01        // ISA / register map draft v0

`endif
