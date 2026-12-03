// SPDX-License-Identifier: Apache-2.0
//
// pc_imem: instruction memory of one engine, built from flip-flops.
//
// This is what makes PinCore reprogrammable after fabrication: the host
// writes a new program here over SPI, and the engine runs it.
//
// Ports:   we / waddr / wdata   write port (from the host SPI interface)
//          raddr / rdata        read port (from the engine's program counter)
// Timing:  write takes effect at the clock edge; read is combinational
//          (rdata changes in the same cycle raddr changes).
// Reset:   contents are NOT reset (saves about 512 reset gates per engine).
//          The engine is disabled after reset, so it never runs an
//          unloaded program; the host must load code before enabling it.

`default_nettype none

module pc_imem #(
    parameter ADDR_W = 5,             // 32 instructions
    parameter DATA_W = 16
) (
    input  wire              clk,
    input  wire              we,
    input  wire [ADDR_W-1:0] waddr,
    input  wire [DATA_W-1:0] wdata,
    input  wire [ADDR_W-1:0] raddr,
    output wire [DATA_W-1:0] rdata
);

  reg [DATA_W-1:0] mem [0:(1 << ADDR_W) - 1];

  always @(posedge clk) begin
    if (we) mem[waddr] <= wdata;
  end

  assign rdata = mem[raddr];

endmodule
