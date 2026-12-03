// SPDX-License-Identifier: Apache-2.0
//
// pc_fifo: small synchronous FIFO built from flip-flops (no SRAM macro).
//
// Used twice per engine: TX FIFO (host -> engine, read by PULL) and
// RX FIFO (engine -> host, written by PUSH).
//
// Ports:   wr_en / wr_data / full    write side; a write while full is ignored
//          rd_en / rd_data / empty   read side; a read while empty is ignored
//          clear                     synchronous flush (engine restart)
//          count                     number of words stored (0..DEPTH)
// Timing:  "first-word fall-through": rd_data always shows the oldest word, so
//          the reader can use rd_data and assert rd_en in the same cycle.
//          A written word is visible on rd_data in the cycle after wr_en.
// How:     pointers have one extra bit. Equal pointers = empty; equal low bits
//          with different top bits = the writer has lapped the reader = full.

`default_nettype none

module pc_fifo #(
    parameter WIDTH      = 32,
    parameter DEPTH_LOG2 = 2          // depth = 4 words; must be >= 1
) (
    input  wire                  clk,
    input  wire                  rst_n,
    input  wire                  clear,
    input  wire                  wr_en,
    input  wire [WIDTH-1:0]      wr_data,
    output wire                  full,
    input  wire                  rd_en,
    output wire [WIDTH-1:0]      rd_data,
    output wire                  empty,
    output wire [DEPTH_LOG2:0]   count
);

  localparam DEPTH = 1 << DEPTH_LOG2;

  reg [WIDTH-1:0]    mem [0:DEPTH-1];
  reg [DEPTH_LOG2:0] wr_ptr_q;
  reg [DEPTH_LOG2:0] rd_ptr_q;

  wire do_write = wr_en && !full;
  wire do_read  = rd_en && !empty;

  assign empty   = (wr_ptr_q == rd_ptr_q);
  assign full    = (wr_ptr_q[DEPTH_LOG2] != rd_ptr_q[DEPTH_LOG2]) &&
                   (wr_ptr_q[DEPTH_LOG2-1:0] == rd_ptr_q[DEPTH_LOG2-1:0]);
  assign count   = wr_ptr_q - rd_ptr_q;
  assign rd_data = mem[rd_ptr_q[DEPTH_LOG2-1:0]];

  // Pointers: reset and clear
  always @(posedge clk) begin
    if (!rst_n || clear) begin
      wr_ptr_q <= {(DEPTH_LOG2 + 1){1'b0}};
      rd_ptr_q <= {(DEPTH_LOG2 + 1){1'b0}};
    end else begin
      if (do_write) wr_ptr_q <= wr_ptr_q + 1'b1;
      if (do_read)  rd_ptr_q <= rd_ptr_q + 1'b1;
    end
  end

  // Storage: no reset needed, empty/full flags say which words are valid
  always @(posedge clk) begin
    if (do_write && !clear) mem[wr_ptr_q[DEPTH_LOG2-1:0]] <= wr_data;
  end

endmodule
