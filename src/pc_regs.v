// SPDX-License-Identifier: Apache-2.0
//
// pc_regs: register file the host reads and writes over SPI (map in docs/host_protocol.md).
//
// Holds: engine enables, pin ownership, IRQ flags + mask, and an 8-byte
// configuration block per engine. Also builds the read-only STATUS register.
//
// Ports:   we / waddr / wdata   write port (one byte per cycle, from pc_host_spi)
//          raddr / rdata        combinational read port
//          eN_cfg [63:0]        engine N config block, byte k = register base+k
// Timing:  writes take effect at the clock edge. eng_restart is a one-cycle
//          pulse in the cycle after CTRL is written with a restart bit set.
// IRQ:     flags_next = (flags & ~clears) | sets: if a set and a clear of the
//          same flag land in one cycle, the set wins, so no event is lost.

`default_nettype none
`include "pc_defs.vh"

module pc_regs (
    input  wire        clk,
    input  wire        rst_n,
    // host access
    input  wire        we,
    input  wire [7:0]  waddr,
    input  wire [7:0]  wdata,
    input  wire [7:0]  raddr,
    output reg  [7:0]  rdata,
    // status inputs, per engine
    input  wire [1:0]  tx_full,
    input  wire [1:0]  tx_empty,
    input  wire [1:0]  rx_full,
    input  wire [1:0]  rx_empty,
    input  wire [4:0]  e0_pc,
    input  wire [4:0]  e1_pc,
    input  wire [1:0]  eng_stalled,
    // IRQ requests from the engines
    input  wire [7:0]  irq_set_e0,
    input  wire [7:0]  irq_clr_e0,
    input  wire [7:0]  irq_set_e1,
    input  wire [7:0]  irq_clr_e1,
    // control outputs
    output reg  [1:0]  eng_enable,
    output reg  [1:0]  eng_restart,
    output wire [15:0] pin_owner,
    output reg  [7:0]  irq_flags,
    output wire        host_irq,
    output wire [63:0] e0_cfg,
    output wire [63:0] e1_cfg
);

  reg [7:0] owner_lo_q, owner_hi_q, irq_mask_q;
  reg [7:0] e0_cfg_q [0:7];
  reg [7:0] e1_cfg_q [0:7];

  assign pin_owner = {owner_hi_q, owner_lo_q};
  assign host_irq  = |(irq_flags & irq_mask_q);
  assign e0_cfg    = {e0_cfg_q[7], e0_cfg_q[6], e0_cfg_q[5], e0_cfg_q[4],
                      e0_cfg_q[3], e0_cfg_q[2], e0_cfg_q[1], e0_cfg_q[0]};
  assign e1_cfg    = {e1_cfg_q[7], e1_cfg_q[6], e1_cfg_q[5], e1_cfg_q[4],
                      e1_cfg_q[3], e1_cfg_q[2], e1_cfg_q[1], e1_cfg_q[0]};

  wire [7:0] status = {rx_empty[1], rx_full[1], tx_empty[1], tx_full[1],
                       rx_empty[0], rx_full[0], tx_empty[0], tx_full[0]};

  wire is_e0_cfg = (waddr[7:4] == 4'h1) && (waddr[3] == 1'b0);   // 0x10..0x17
  wire is_e1_cfg = (waddr[7:4] == 4'h2) && (waddr[3] == 1'b0);   // 0x20..0x27
  wire host_clr_irq = we && (waddr == `PC_REG_IRQ);

  integer k;

  always @(posedge clk) begin
    if (!rst_n) begin
      eng_enable  <= 2'b00;
      eng_restart <= 2'b00;
      owner_lo_q  <= 8'd0;
      owner_hi_q  <= 8'd0;
      irq_mask_q  <= 8'd0;
      for (k = 0; k < 8; k = k + 1) begin
        e0_cfg_q[k] <= 8'd0;
        e1_cfg_q[k] <= 8'd0;
      end
      e0_cfg_q[0] <= 8'd1;                 // divider = 1 (full speed) by default
      e1_cfg_q[0] <= 8'd1;
    end else begin
      eng_restart <= 2'b00;                // pulse lasts one cycle
      if (we) begin
        case (waddr)
          `PC_REG_CTRL: begin
            eng_enable  <= wdata[1:0];
            eng_restart <= wdata[5:4];
          end
          `PC_REG_OWNER_LO: owner_lo_q <= wdata;
          `PC_REG_OWNER_HI: owner_hi_q <= wdata;
          `PC_REG_IRQ_MASK: irq_mask_q <= wdata;
          default: begin
            if (is_e0_cfg) e0_cfg_q[waddr[2:0]] <= wdata;
            if (is_e1_cfg) e1_cfg_q[waddr[2:0]] <= wdata;
          end
        endcase
      end
    end
  end

  // IRQ flags: engines set/clear, host clears by writing 1s
  wire [7:0] irq_sets = irq_set_e0 | irq_set_e1;
  wire [7:0] irq_clrs = irq_clr_e0 | irq_clr_e1 | (host_clr_irq ? wdata : 8'd0);

  always @(posedge clk) begin
    if (!rst_n) irq_flags <= 8'd0;
    else        irq_flags <= (irq_flags & ~irq_clrs) | irq_sets;
  end

  // Read mux
  always @(*) begin
    case (raddr)
      `PC_REG_CHIP_ID:  rdata = `PC_CHIP_ID;
      `PC_REG_VERSION:  rdata = `PC_VERSION;
      `PC_REG_CTRL:     rdata = {6'd0, eng_enable};
      `PC_REG_STATUS:   rdata = status;
      `PC_REG_OWNER_LO: rdata = owner_lo_q;
      `PC_REG_OWNER_HI: rdata = owner_hi_q;
      `PC_REG_IRQ:      rdata = irq_flags;
      `PC_REG_IRQ_MASK: rdata = irq_mask_q;
      8'h18:            rdata = {eng_stalled[0], 2'd0, e0_pc};   // E0 STATE
      8'h28:            rdata = {eng_stalled[1], 2'd0, e1_pc};   // E1 STATE
      default: begin
        if (raddr[7:3] == 5'b0001_0)      rdata = e0_cfg_q[raddr[2:0]];
        else if (raddr[7:3] == 5'b0010_0) rdata = e1_cfg_q[raddr[2:0]];
        else                              rdata = 8'd0;
      end
    endcase
  end

endmodule
