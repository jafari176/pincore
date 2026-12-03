// SPDX-License-Identifier: Apache-2.0
//
// pc_engine: one PinCore pin engine (ISA draft v0, see docs/isa.md).
//
// A tiny processor whose instructions set pins, read pins, shift bits and wait.
// Serial protocols are programs for it. Two identical engines sit on the chip.
//
// State:   PC (5 bit), X and Y (32-bit scratch / loop counters),
//          OSR (output shift register, fed by PULL from the TX FIFO),
//          ISR (input shift register, emptied by PUSH into the RX FIFO),
//          shift counts for OSR/ISR, delay counter, pin output and direction latches.
//
// Timing:  the engine acts only on cycles where tick = 1 (from pc_clkdiv).
//          Each tick it either counts down a pending delay, or issues the
//          instruction at PC. An instruction with delay d takes 1 + d ticks.
//          An instruction that stalls (WAIT not met, PULL on empty, PUSH on
//          full, when blocking) is retried every tick and changes nothing,
//          except that its side-set value is still driven.
//          pins_in must already be synchronised (2 cycles of latency).
//
// Coding:  one combinational block computes every next-state value (*_d)
//          and the one-cycle strobes; one clocked block stores them.

`default_nettype none
`include "pc_defs.vh"

module pc_engine (
    input  wire        clk,
    input  wire        rst_n,
    input  wire        enable,          // 0 = engine frozen (state kept)
    input  wire        restart,         // 1 = clear PC, registers, counters (pins kept)
    input  wire        tick,            // step enable from the clock divider
    // configuration (from pc_regs)
    input  wire [3:0]  out_base,        // first pin written by OUT/MOV PINS
    input  wire [3:0]  out_count,       // number of pins written by OUT/MOV PINS (0-8)
    input  wire [3:0]  set_base,        // first pin written by SET PINS
    input  wire [3:0]  set_count,       // number of pins written by SET PINS (0-5)
    input  wire [3:0]  in_base,         // pin that becomes bit 0 for IN PINS / WAIT PIN
    input  wire [3:0]  jmp_pin,         // pin tested by JMP PIN
    input  wire [3:0]  sideset_pin,     // pin driven by the side-set bit
    input  wire        sideset_en,      // 1 = instr[11] is side-set, delay is 3 bits
    input  wire        out_shift_right, // 1 = OUT takes LSB first (UART); 0 = MSB first (SPI)
    input  wire        in_shift_right,  // 1 = IN fills from the MSB end; 0 = from the LSB end
    input  wire [4:0]  pull_thresh,     // OSR is "empty" after this many bits (0 = 32)
    // instruction memory
    output wire [4:0]  pc,
    input  wire [15:0] instr,
    // pins (16-entry engine pin space, mapped to real pads in project.v)
    input  wire [15:0] pins_in,
    output reg  [15:0] pins_out,
    output reg  [15:0] pins_dir,        // 1 = output
    // TX FIFO (host -> engine)
    input  wire        tx_empty,
    input  wire [31:0] tx_data,
    output reg         tx_pop,
    // RX FIFO (engine -> host)
    input  wire        rx_full,
    output wire [31:0] rx_data,
    output reg         rx_push,
    // IRQ flags shared by all engines and the host
    input  wire [7:0]  irq_flags,
    output reg  [7:0]  irq_set,
    output reg  [7:0]  irq_clr,
    // status
    output wire        stalled
);

  // ------------------------------------------------------------------
  // Registers
  // ------------------------------------------------------------------
  reg [4:0]  pc_q;
  reg [31:0] x_q, y_q, isr_q, osr_q;
  reg [5:0]  isr_cnt_q, osr_cnt_q;      // bits shifted since last PUSH / PULL (saturate at 32)
  reg [3:0]  delay_q;
  reg        stalled_q;

  assign pc      = pc_q;
  assign rx_data = isr_q;
  assign stalled = stalled_q;

  // ------------------------------------------------------------------
  // Instruction fields
  // ------------------------------------------------------------------
  wire [3:0] opcode    = instr[15:12];
  wire [7:0] operand   = instr[7:0];
  wire       side_val  = instr[11];
  wire [3:0] delay_fld = sideset_en ? {1'b0, instr[10:8]} : instr[11:8];
  wire [2:0] loc       = operand[7:5];                       // IN/OUT/SET location
  wire [5:0] n_bits    = (operand[4:0] == 5'd0) ? 6'd32 : {1'b0, operand[4:0]};
  wire [31:0] n_mask   = (n_bits == 6'd32) ? 32'hFFFF_FFFF : ((32'd1 << n_bits) - 32'd1);

  wire [5:0] thresh    = (pull_thresh == 5'd0) ? 6'd32 : {1'b0, pull_thresh};
  wire       osr_empty = (osr_cnt_q >= thresh);

  // ------------------------------------------------------------------
  // Helper functions
  // ------------------------------------------------------------------
  // Rotate right: bit i of the result is v[(i + s) mod 16]
  function [15:0] rotr16;
    input [15:0] v;
    input [3:0]  s;
    integer i;
    reg [3:0] idx;
    begin
      for (i = 0; i < 16; i = i + 1) begin
        idx       = i[3:0] + s;
        rotr16[i] = v[idx];
      end
    end
  endfunction

  // Value of a location when it is used as a source (IN, MOV)
  function [31:0] read_loc;
    input [2:0]  l;
    input [15:0] p;
    input [31:0] xv, yv, iv, ov;
    begin
      case (l)
        `PC_LOC_PINS: read_loc = {16'd0, p};
        `PC_LOC_X:    read_loc = xv;
        `PC_LOC_Y:    read_loc = yv;
        `PC_LOC_ISR:  read_loc = iv;
        `PC_LOC_OSR:  read_loc = ov;
        default:      read_loc = 32'd0;       // NULL, PINDIRS, PC read as 0
      endcase
    end
  endfunction

  // Write data[0..count-1] into pins base..base+count-1 (wrapping at 16)
  function [15:0] write_pins;
    input [15:0] cur;
    input [3:0]  base;
    input [3:0]  count;
    input [31:0] data;
    integer i;
    reg [3:0] idx;
    begin
      write_pins = cur;
      for (i = 0; i < 8; i = i + 1) begin
        if (i[3:0] < count) begin
          idx = base + i[3:0];
          write_pins[idx] = data[i];
        end
      end
    end
  endfunction

  function [31:0] bit_reverse;
    input [31:0] v;
    integer i;
    begin
      for (i = 0; i < 32; i = i + 1) bit_reverse[i] = v[31-i];
    end
  endfunction

  function [5:0] sat_add;                   // a + b, saturating at 32
    input [5:0] a;
    input [5:0] b;
    reg [6:0] s;
    begin
      s = {1'b0, a} + {1'b0, b};
      sat_add = (s > 7'd32) ? 6'd32 : s[5:0];
    end
  endfunction

  // ------------------------------------------------------------------
  // Datapath helpers for IN / OUT / MOV
  // ------------------------------------------------------------------
  // Input pins rotated so that pin in_base becomes bit 0
  wire [15:0] pins_rot = rotr16(pins_in, in_base);

  // OUT: the n bits leaving the OSR, and the OSR after shifting
  wire [31:0] out_data    = out_shift_right ? (osr_q & n_mask) : (osr_q >> (6'd32 - n_bits));
  wire [31:0] osr_shifted = out_shift_right ? (osr_q >> n_bits) : (osr_q << n_bits);

  // IN: n bits of the source shifted into the ISR
  wire [31:0] in_src    = read_loc(loc, pins_rot, x_q, y_q, isr_q, osr_q) & n_mask;
  wire [31:0] isr_in    = in_shift_right ? ((isr_q >> n_bits) | (in_src << (6'd32 - n_bits)))
                                         : ((isr_q << n_bits) | in_src);

  // MOV: source value after the optional operation
  wire [31:0] mov_src = read_loc(operand[2:0], pins_rot, x_q, y_q, isr_q, osr_q);
  reg  [31:0] mov_val;
  always @(*) begin
    case (operand[4:3])
      `PC_MOV_INV: mov_val = ~mov_src;
      `PC_MOV_REV: mov_val = bit_reverse(mov_src);
      default:     mov_val = mov_src;
    endcase
  end

  // ------------------------------------------------------------------
  // Next-state logic
  // ------------------------------------------------------------------
  reg [4:0]  pc_d;
  reg [31:0] x_d, y_d, isr_d, osr_d;
  reg [5:0]  isr_cnt_d, osr_cnt_d;
  reg [3:0]  delay_d;
  reg [15:0] pins_out_d, pins_dir_d;
  reg        stall;
  reg        jump;
  reg [4:0]  jump_addr;
  reg        wait_val;

  always @(*) begin
    // Default: everything holds, no strobes
    pc_d       = pc_q;
    x_d        = x_q;
    y_d        = y_q;
    isr_d      = isr_q;
    osr_d      = osr_q;
    isr_cnt_d  = isr_cnt_q;
    osr_cnt_d  = osr_cnt_q;
    delay_d    = delay_q;
    pins_out_d = pins_out;
    pins_dir_d = pins_dir;
    stall      = 1'b0;
    jump       = 1'b0;
    jump_addr  = operand[4:0];
    wait_val   = 1'b0;
    tx_pop     = 1'b0;
    rx_push    = 1'b0;
    irq_set    = 8'd0;
    irq_clr    = 8'd0;

    if (enable && tick) begin
      if (delay_q != 4'd0) begin
        delay_d = delay_q - 4'd1;                  // still waiting out a delay
      end else begin
        case (opcode)
          `PC_OP_JMP: begin
            case (operand[7:5])
              `PC_JMP_ALWAYS:   jump = 1'b1;
              `PC_JMP_NOT_X:    jump = (x_q == 32'd0);
              `PC_JMP_X_DEC:    begin jump = (x_q != 32'd0); x_d = x_q - 32'd1; end
              `PC_JMP_NOT_Y:    jump = (y_q == 32'd0);
              `PC_JMP_Y_DEC:    begin jump = (y_q != 32'd0); y_d = y_q - 32'd1; end
              `PC_JMP_X_NE_Y:   jump = (x_q != y_q);
              `PC_JMP_PIN:      jump = pins_in[jmp_pin];
              default:          jump = !osr_empty;  // PC_JMP_NOT_OSRE
            endcase
          end

          `PC_OP_WAIT: begin
            case (operand[6:5])
              `PC_WAIT_GPIO: wait_val = pins_in[operand[3:0]];
              `PC_WAIT_PIN:  wait_val = pins_rot[operand[3:0]];
              `PC_WAIT_IRQ:  wait_val = irq_flags[operand[2:0]];
              default:       wait_val = operand[7];  // reserved source: never waits
            endcase
            if (wait_val != operand[7])
              stall = 1'b1;
            else if (operand[6:5] == `PC_WAIT_IRQ && operand[7])
              irq_clr[operand[2:0]] = 1'b1;          // consume the flag we waited for
          end

          `PC_OP_IN: begin
            isr_d     = isr_in;
            isr_cnt_d = sat_add(isr_cnt_q, n_bits);
          end

          `PC_OP_OUT: begin
            osr_d     = osr_shifted;
            osr_cnt_d = sat_add(osr_cnt_q, n_bits);
            case (loc)
              `PC_LOC_PINS:    pins_out_d = write_pins(pins_out, out_base, out_count, out_data);
              `PC_LOC_X:       x_d = out_data;
              `PC_LOC_Y:       y_d = out_data;
              `PC_LOC_PINDIRS: pins_dir_d = write_pins(pins_dir, out_base, out_count, out_data);
              `PC_LOC_PC:      begin jump = 1'b1; jump_addr = out_data[4:0]; end
              `PC_LOC_ISR:     begin isr_d = out_data; isr_cnt_d = n_bits; end
              default: ;                             // NULL, OSR: bits discarded
            endcase
          end

          `PC_OP_PUSH: begin
            if (rx_full) begin
              stall = operand[0];                    // non-blocking push on full does nothing
            end else begin
              rx_push   = 1'b1;
              isr_d     = 32'd0;
              isr_cnt_d = 6'd0;
            end
          end

          `PC_OP_PULL: begin
            if (!tx_empty) begin
              tx_pop    = 1'b1;
              osr_d     = tx_data;
              osr_cnt_d = 6'd0;
            end else if (operand[0]) begin
              stall = 1'b1;                          // blocking pull waits for data
            end else begin
              osr_d     = x_q;                       // non-blocking pull on empty copies X
              osr_cnt_d = 6'd0;
            end
          end

          `PC_OP_MOV: begin
            case (operand[7:5])
              `PC_LOC_PINS:    pins_out_d = write_pins(pins_out, out_base, out_count, mov_val);
              `PC_LOC_X:       x_d = mov_val;
              `PC_LOC_Y:       y_d = mov_val;
              `PC_LOC_PINDIRS: pins_dir_d = write_pins(pins_dir, out_base, out_count, mov_val);
              `PC_LOC_PC:      begin jump = 1'b1; jump_addr = mov_val[4:0]; end
              `PC_LOC_ISR:     begin isr_d = mov_val; isr_cnt_d = 6'd0; end
              `PC_LOC_OSR:     begin osr_d = mov_val; osr_cnt_d = 6'd0; end
              default: ;                             // NULL
            endcase
          end

          `PC_OP_IRQ: begin
            if (operand[6]) irq_clr[operand[2:0]] = 1'b1;
            else            irq_set[operand[2:0]] = 1'b1;
          end

          `PC_OP_SET: begin
            case (loc)
              `PC_LOC_PINS:    pins_out_d = write_pins(pins_out, set_base, set_count, {27'd0, operand[4:0]});
              `PC_LOC_X:       x_d = {27'd0, operand[4:0]};
              `PC_LOC_Y:       y_d = {27'd0, operand[4:0]};
              `PC_LOC_PINDIRS: pins_dir_d = write_pins(pins_dir, set_base, set_count, {27'd0, operand[4:0]});
              default: ;
            endcase
          end

          default: ;                                 // NOP and reserved opcodes 10-15
        endcase

        // Side-set is driven whenever an instruction issues (even if it stalls)
        // and wins over an OUT/SET/MOV to the same pin.
        if (sideset_en) pins_out_d[sideset_pin] = side_val;

        if (!stall) begin
          pc_d    = jump ? jump_addr : pc_q + 5'd1;
          delay_d = delay_fld;
        end
      end
    end
  end

  // ------------------------------------------------------------------
  // State registers
  // ------------------------------------------------------------------
  always @(posedge clk) begin
    if (!rst_n || restart) begin
      pc_q      <= 5'd0;
      x_q       <= 32'd0;
      y_q       <= 32'd0;
      isr_q     <= 32'd0;
      osr_q     <= 32'd0;
      isr_cnt_q <= 6'd0;
      osr_cnt_q <= 6'd32;                          // OSR starts empty
      delay_q   <= 4'd0;
      stalled_q <= 1'b0;
    end else begin
      pc_q      <= pc_d;
      x_q       <= x_d;
      y_q       <= y_d;
      isr_q     <= isr_d;
      osr_q     <= osr_d;
      isr_cnt_q <= isr_cnt_d;
      osr_cnt_q <= osr_cnt_d;
      delay_q   <= delay_d;
      if (enable && tick) stalled_q <= stall;
    end
  end

  // Pin latches survive a restart; after reset every pin is an input driving 0
  always @(posedge clk) begin
    if (!rst_n) begin
      pins_out <= 16'd0;
      pins_dir <= 16'd0;
    end else begin
      pins_out <= pins_out_d;
      pins_dir <= pins_dir_d;
    end
  end

endmodule
