/*
 * Copyright (c) 2026 Syed Ali Hussnain Jafari
 * SPDX-License-Identifier: Apache-2.0
 *
 * tt_um_jafari176_pincore: PinCore top level (ISA draft v0).
 *
 * Wiring only: input synchronisers, host SPI, register file, two engines
 * (each with clock divider, instruction memory, TX and RX FIFO), and the
 * pin mux. Block diagram: docs/architecture.md.
 *
 * Pad map
 *   ui_in[0]   host SPI SCK         uo_out[0]   host SPI MISO
 *   ui_in[1]   host SPI CS_n        uo_out[1]   host IRQ (IRQ flags & IRQ_MASK)
 *   ui_in[2]   host SPI MOSI        uo_out[7:2] engine pins 8..13 (output only)
 *   ui_in[7:3] engine pins 8..12 (input only)
 *   uio[7:0]   engine pins 0..7 (bidirectional; direction from the engine's PINDIRS)
 *
 * Engine pin space (16 entries, shared by both engines):
 *   pin 0-7    out -> uio_out[0-7], oe -> uio_oe[0-7], in <- uio_in[0-7]
 *   pin 8-13   out -> uo_out[2-7]  (direction ignored)
 *   pin 8-12   in  <- ui_in[3-7]
 *   pin 13-15  in reads 0; pin 14-15 out goes nowhere
 * Which engine drives an output pin is chosen per pin by the PIN_OWNER register.
 *
 * Reset: both engines disabled, every uio pin an input (uio_oe = 0).
 */

`default_nettype none
`include "pc_defs.vh"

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

  // ------------------------------------------------------------------
  // Input synchronisers (2 flops each)
  // ------------------------------------------------------------------
  wire spi_sck, spi_cs_n, spi_mosi;
  pc_sync #(.WIDTH(3), .RESET_VAL(3'b010)) u_sync_host (   // CS_n resets to 1 (idle)
      .clk(clk), .rst_n(rst_n),
      .d(ui_in[2:0]), .q({spi_mosi, spi_cs_n, spi_sck})
  );

  wire [12:0] gpio_sync;
  pc_sync #(.WIDTH(13)) u_sync_gpio (
      .clk(clk), .rst_n(rst_n),
      .d({ui_in[7:3], uio_in}), .q(gpio_sync)
  );
  wire [15:0] pins_in = {3'b000, gpio_sync};

  // ------------------------------------------------------------------
  // Host SPI interface and register file
  // ------------------------------------------------------------------
  wire        imem_we, imem_eng;
  wire [4:0]  imem_addr;
  wire [15:0] imem_wdata;
  wire        reg_we;
  wire [7:0]  reg_waddr, reg_wdata, reg_raddr, reg_rdata;
  wire        txf_push, txf_eng, rxf_pop, rxf_eng;
  wire [31:0] txf_data;
  wire        host_miso, host_irq;

  wire [1:0]  tx_full, tx_empty, rx_full, rx_empty;
  wire [31:0] rx_head0, rx_head1;
  wire [4:0]  e0_pc, e1_pc;
  wire [1:0]  eng_stalled;
  wire [7:0]  irq_set0, irq_clr0, irq_set1, irq_clr1, irq_flags;
  wire [1:0]  eng_enable, eng_restart;
  wire [15:0] pin_owner;
  wire [63:0] e0_cfg, e1_cfg;

  pc_host_spi u_host (
      .clk(clk), .rst_n(rst_n),
      .sck(spi_sck), .cs_n(spi_cs_n), .mosi(spi_mosi), .miso(host_miso),
      .imem_we(imem_we), .imem_eng(imem_eng), .imem_addr(imem_addr), .imem_wdata(imem_wdata),
      .reg_we(reg_we), .reg_waddr(reg_waddr), .reg_wdata(reg_wdata),
      .reg_raddr(reg_raddr), .reg_rdata(reg_rdata),
      .txf_push(txf_push), .txf_eng(txf_eng), .txf_data(txf_data),
      .rxf_pop(rxf_pop), .rxf_eng(rxf_eng),
      .rxf_data0(rx_head0), .rxf_data1(rx_head1), .rxf_empty(rx_empty)
  );

  pc_regs u_regs (
      .clk(clk), .rst_n(rst_n),
      .we(reg_we), .waddr(reg_waddr), .wdata(reg_wdata),
      .raddr(reg_raddr), .rdata(reg_rdata),
      .tx_full(tx_full), .tx_empty(tx_empty), .rx_full(rx_full), .rx_empty(rx_empty),
      .e0_pc(e0_pc), .e1_pc(e1_pc), .eng_stalled(eng_stalled),
      .irq_set_e0(irq_set0), .irq_clr_e0(irq_clr0),
      .irq_set_e1(irq_set1), .irq_clr_e1(irq_clr1),
      .eng_enable(eng_enable), .eng_restart(eng_restart),
      .pin_owner(pin_owner), .irq_flags(irq_flags), .host_irq(host_irq),
      .e0_cfg(e0_cfg), .e1_cfg(e1_cfg)
  );

  // ------------------------------------------------------------------
  // Two identical engines
  // ------------------------------------------------------------------
  wire [15:0] e0_pins_out, e0_pins_dir, e1_pins_out, e1_pins_dir;

  pc_engine_slice u_e0 (
      .clk(clk), .rst_n(rst_n),
      .enable(eng_enable[0]), .restart(eng_restart[0]), .cfg(e0_cfg),
      .imem_we(imem_we && !imem_eng), .imem_addr(imem_addr), .imem_wdata(imem_wdata),
      .txf_push(txf_push && !txf_eng), .txf_data(txf_data),
      .rxf_pop(rxf_pop && !rxf_eng),
      .tx_full(tx_full[0]), .tx_empty(tx_empty[0]), .rx_full(rx_full[0]), .rx_empty(rx_empty[0]),
      .rx_head(rx_head0),
      .pins_in(pins_in), .pins_out(e0_pins_out), .pins_dir(e0_pins_dir),
      .irq_flags(irq_flags), .irq_set(irq_set0), .irq_clr(irq_clr0),
      .pc(e0_pc), .stalled(eng_stalled[0])
  );

  pc_engine_slice u_e1 (
      .clk(clk), .rst_n(rst_n),
      .enable(eng_enable[1]), .restart(eng_restart[1]), .cfg(e1_cfg),
      .imem_we(imem_we && imem_eng), .imem_addr(imem_addr), .imem_wdata(imem_wdata),
      .txf_push(txf_push && txf_eng), .txf_data(txf_data),
      .rxf_pop(rxf_pop && rxf_eng),
      .tx_full(tx_full[1]), .tx_empty(tx_empty[1]), .rx_full(rx_full[1]), .rx_empty(rx_empty[1]),
      .rx_head(rx_head1),
      .pins_in(pins_in), .pins_out(e1_pins_out), .pins_dir(e1_pins_dir),
      .irq_flags(irq_flags), .irq_set(irq_set1), .irq_clr(irq_clr1),
      .pc(e1_pc), .stalled(eng_stalled[1])
  );

  // ------------------------------------------------------------------
  // Pin mux: each pin is driven by the engine PIN_OWNER selects
  // ------------------------------------------------------------------
  wire [15:0] pin_out = (pin_owner & e1_pins_out) | (~pin_owner & e0_pins_out);
  wire [15:0] pin_dir = (pin_owner & e1_pins_dir) | (~pin_owner & e0_pins_dir);

  assign uio_out = pin_out[7:0];
  assign uio_oe  = pin_dir[7:0];
  assign uo_out  = {pin_out[13:8], host_irq, host_miso};

  // Unused, listed to keep the linter quiet
  wire _unused = &{ena, pin_out[15:14], pin_dir[15:8], 1'b0};

endmodule
/* verilator lint_on DECLFILENAME */
