// SPDX-License-Identifier: Apache-2.0
//
// pc_engine_slice: one complete engine with its private parts.
//
//   pc_clkdiv  -> tick ---------------------+
//   pc_imem    -> instr (read at PC) ------>|
//   TX pc_fifo -> tx_data (PULL) ---------->|  pc_engine  -> pins_out / pins_dir
//   RX pc_fifo <- rx_data (PUSH) <----------|
//
// The top level instantiates this twice. It also unpacks the engine's 8-byte
// config block (register base + offset, see pc_defs.vh) into named signals.
//
// Restart: clears the engine state and flushes both FIFOs in the same cycle.

`default_nettype none

module pc_engine_slice (
    input  wire        clk,
    input  wire        rst_n,
    input  wire        enable,
    input  wire        restart,
    input  wire [63:0] cfg,
    // host writes
    input  wire        imem_we,
    input  wire [4:0]  imem_addr,
    input  wire [15:0] imem_wdata,
    input  wire        txf_push,
    input  wire [31:0] txf_data,
    input  wire        rxf_pop,
    // FIFO status for the host
    output wire        tx_full,
    output wire        tx_empty,
    output wire        rx_full,
    output wire        rx_empty,
    output wire [31:0] rx_head,
    // pins and IRQs
    input  wire [15:0] pins_in,
    output wire [15:0] pins_out,
    output wire [15:0] pins_dir,
    input  wire [7:0]  irq_flags,
    output wire [7:0]  irq_set,
    output wire [7:0]  irq_clr,
    // debug
    output wire [4:0]  pc,
    output wire        stalled
);

  // ---- config block unpacking (byte k = register base + k) ----
  wire [15:0] div_int         = cfg[15:0];        // bytes 0,1
  wire [7:0]  div_frac        = cfg[23:16];       // byte 2
  wire [3:0]  out_base        = cfg[27:24];       // byte 3
  wire [3:0]  out_count       = cfg[31:28];
  wire [3:0]  set_base        = cfg[35:32];       // byte 4
  wire [3:0]  set_count       = cfg[39:36];
  wire [3:0]  in_base         = cfg[43:40];       // byte 5
  wire [3:0]  jmp_pin         = cfg[47:44];
  wire [3:0]  sideset_pin     = cfg[51:48];       // byte 6
  wire        sideset_en      = cfg[52];
  wire        out_shift_right = cfg[53];
  wire        in_shift_right  = cfg[54];
  wire [4:0]  pull_thresh     = cfg[60:56];       // byte 7
  wire        _unused_cfg     = &{cfg[55], cfg[63:61], 1'b0};

  // ---- parts ----
  wire        tick;
  wire [15:0] instr;
  wire [31:0] tx_head, rx_data;
  wire        tx_pop, rx_push;

  pc_clkdiv u_div (
      .clk(clk), .rst_n(rst_n), .enable(enable && !restart),
      .div_int(div_int), .div_frac(div_frac), .tick(tick)
  );

  pc_imem u_imem (
      .clk(clk), .we(imem_we), .waddr(imem_addr), .wdata(imem_wdata),
      .raddr(pc), .rdata(instr)
  );

  /* verilator lint_off PINCONNECTEMPTY */
  pc_fifo u_txf (
      .clk(clk), .rst_n(rst_n), .clear(restart),
      .wr_en(txf_push), .wr_data(txf_data), .full(tx_full),
      .rd_en(tx_pop), .rd_data(tx_head), .empty(tx_empty), .count()
  );

  pc_fifo u_rxf (
      .clk(clk), .rst_n(rst_n), .clear(restart),
      .wr_en(rx_push), .wr_data(rx_data), .full(rx_full),
      .rd_en(rxf_pop), .rd_data(rx_head), .empty(rx_empty), .count()
  );
  /* verilator lint_on PINCONNECTEMPTY */

  pc_engine u_engine (
      .clk(clk), .rst_n(rst_n), .enable(enable), .restart(restart), .tick(tick),
      .out_base(out_base), .out_count(out_count),
      .set_base(set_base), .set_count(set_count),
      .in_base(in_base), .jmp_pin(jmp_pin),
      .sideset_pin(sideset_pin), .sideset_en(sideset_en),
      .out_shift_right(out_shift_right), .in_shift_right(in_shift_right),
      .pull_thresh(pull_thresh),
      .pc(pc), .instr(instr),
      .pins_in(pins_in), .pins_out(pins_out), .pins_dir(pins_dir),
      .tx_empty(tx_empty), .tx_data(tx_head), .tx_pop(tx_pop),
      .rx_full(rx_full), .rx_data(rx_data), .rx_push(rx_push),
      .irq_flags(irq_flags), .irq_set(irq_set), .irq_clr(irq_clr),
      .stalled(stalled)
  );

endmodule
