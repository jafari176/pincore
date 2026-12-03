// SPDX-License-Identifier: Apache-2.0
//
// pc_sync: 2-flop synchroniser for asynchronous inputs.
//
// Why: an external pin can change at any moment, including right at a clock
// edge. The first flop may then go metastable (neither 0 nor 1 for a while);
// the second flop gives it a full clock period to settle before any logic
// sees the value. Every ui_in / uio_in bit the design uses passes through here.
//
// Ports:   d [WIDTH-1:0]  asynchronous input
//          q [WIDTH-1:0]  synchronised output
// Timing:  q follows d with 2 clock cycles of latency (plus up to 1 cycle of
//          sampling uncertainty, because d can change anywhere in a cycle).
// Reset:   both stages load RESET_VAL (use 1 for idle-high signals like CS_n).

`default_nettype none

module pc_sync #(
    parameter WIDTH     = 1,
    parameter RESET_VAL = 0
) (
    input  wire             clk,
    input  wire             rst_n,
    input  wire [WIDTH-1:0] d,
    output wire [WIDTH-1:0] q
);

  reg [WIDTH-1:0] stage1_q;
  reg [WIDTH-1:0] stage2_q;

  always @(posedge clk) begin
    if (!rst_n) begin
      stage1_q <= RESET_VAL[WIDTH-1:0];
      stage2_q <= RESET_VAL[WIDTH-1:0];
    end else begin
      stage1_q <= d;
      stage2_q <= stage1_q;
    end
  end

  assign q = stage2_q;

endmodule
