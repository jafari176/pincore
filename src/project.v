/*
 * Copyright (c) 2026 Syed Ali Hussnain Jafari
 * SPDX-License-Identifier: Apache-2.0
 *
 * tt_um_jafari176_pincore: top level of PinCore.
 *
 * M0 PLACEHOLDER: a free-running 8-bit counter on uo_out. Its only job is to
 * prove the Tiny Tapeout flow (synthesis -> P&R -> GDS -> precheck -> GL test)
 * works end to end in 8x4 tiles before any real PinCore RTL exists.
 *
 * Timing: uo_out increments by 1 every rising clk edge; synchronous active-low
 *         reset clears it to 0 (uo_out == 0 on the first edge after reset).
 * uio:    all bidirectional pins are inputs (uio_oe = 0), as in the final
 *         design's reset state (CLAUDE.md section 5, rule 8).
 */

`default_nettype none

// The Tiny Tapeout template fixes this file's name as project.v, so it cannot
// match the module name; waive only that one Verilator style warning.
/* verilator lint_off DECLFILENAME */
module tt_um_jafari176_pincore (
    input  wire [7:0] ui_in,    // Dedicated inputs
    output wire [7:0] uo_out,   // Dedicated outputs
    input  wire [7:0] uio_in,   // IOs: Input path
    output wire [7:0] uio_out,  // IOs: Output path
    output wire [7:0] uio_oe,   // IOs: Enable path (active high: 0=input, 1=output)
    input  wire       ena,      // always 1 when the design is powered, so you can ignore it
    input  wire       clk,      // clock
    input  wire       rst_n     // reset_n - low to reset
);

  reg [7:0] count_q;

  always @(posedge clk) begin
    if (!rst_n) count_q <= 8'd0;
    else        count_q <= count_q + 8'd1;
  end

  assign uo_out  = count_q;
  assign uio_out = 8'd0;
  assign uio_oe  = 8'd0;        // all uio pins are inputs (hi-Z)

  // Unused inputs, listed to keep the linter quiet
  wire _unused = &{ena, ui_in, uio_in, 1'b0};

endmodule
/* verilator lint_on DECLFILENAME */
