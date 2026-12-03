// SPDX-License-Identifier: Apache-2.0
//
// pc_clkdiv: fractional clock divider that produces an engine "tick".
//
// The engine runs one instruction step per tick. Choosing the divider sets
// the protocol speed, e.g. 50 MHz / (8 ticks per bit * 54.25) = 115200 baud.
//
// Ports:   div_int  [15:0]  integer part (1 = tick every cycle, 0 = 65536)
//          div_frac [7:0]   fractional part, in 1/256 steps
//          tick             one-cycle pulse, average period div_int + div_frac/256
// Timing:  tick is registered. After enable rises, the first tick comes one
//          cycle later. With div_int = 1 and div_frac = 0, tick stays high.
// How:     a down-counter sets the period. Each tick also adds div_frac to an
//          8-bit accumulator; when it overflows, that period is one cycle
//          longer. Over 256 ticks the average period is exactly div_int + frac/256.
//          (div_int = 0 means 65536 and ignores div_frac.)

`default_nettype none

module pc_clkdiv (
    input  wire        clk,
    input  wire        rst_n,
    input  wire        enable,
    input  wire [15:0] div_int,
    input  wire [7:0]  div_frac,
    output reg         tick
);

  reg  [15:0] count_q;
  reg  [7:0]  acc_q;

  wire [8:0]  acc_sum = {1'b0, acc_q} + {1'b0, div_frac};   // [8] = carry = add one cycle
  wire [15:0] reload  = (div_int == 16'd0) ? 16'hFFFF
                                           : div_int - 16'd1 + {15'd0, acc_sum[8]};

  always @(posedge clk) begin
    if (!rst_n || !enable) begin
      count_q <= 16'd0;
      acc_q   <= 8'd0;
      tick    <= 1'b0;
    end else if (count_q == 16'd0) begin
      tick    <= 1'b1;
      count_q <= reload;
      acc_q   <= (div_int == 16'd0) ? acc_q : acc_sum[7:0];
    end else begin
      tick    <= 1'b0;
      count_q <= count_q - 16'd1;
    end
  end

endmodule
