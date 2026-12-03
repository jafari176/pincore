// SPDX-License-Identifier: Apache-2.0
//
// pc_host_spi: SPI target (mode 0, MSB first) that the host uses to load
// programs, configure engines and move data. Protocol: docs/host_protocol.md.
//
// A transaction is CS_n low, a command byte, an argument byte, then data
// bytes, then CS_n high. Commands: WRITE_IMEM, WRITE_REG, WRITE_TXF,
// READ_RXF, READ_REG (codes in pc_defs.vh).
//
// Clocking: the SPI pins are sampled with the system clock (after pc_sync),
// and SCK edges are found by comparing with the previous sample. So there is
// only one clock domain. Cost: SCK must be slow enough that each SCK half
// period lasts at least 4 system clocks (SCK <= clk / 8, about 6 MHz at 50 MHz).
//
// Ports:   sck / cs_n / mosi  synchronised SPI inputs
//          miso               SPI output (0 while CS_n is high)
//          *_we / *_push / *_pop   one-cycle strobes to the rest of the chip
// Timing:  MOSI is sampled on SCK rising edges, MISO changes after falling
//          edges (mode 0). A byte's action happens 1 cycle after its 8th rising edge.

`default_nettype none
`include "pc_defs.vh"

module pc_host_spi (
    input  wire        clk,
    input  wire        rst_n,
    input  wire        sck,
    input  wire        cs_n,
    input  wire        mosi,
    output wire        miso,
    // instruction memory write
    output reg         imem_we,
    output reg         imem_eng,
    output reg  [4:0]  imem_addr,
    output reg  [15:0] imem_wdata,
    // register access
    output reg         reg_we,
    output reg  [7:0]  reg_waddr,
    output reg  [7:0]  reg_wdata,
    output wire [7:0]  reg_raddr,
    input  wire [7:0]  reg_rdata,
    // TX FIFO write
    output reg         txf_push,
    output reg         txf_eng,
    output reg  [31:0] txf_data,
    // RX FIFO read
    output reg         rxf_pop,
    output reg         rxf_eng,
    input  wire [31:0] rxf_data0,
    input  wire [31:0] rxf_data1,
    input  wire [1:0]  rxf_empty
);

  localparam ST_CMD  = 2'd0;               // next byte is the command
  localparam ST_ARG  = 2'd1;               // next byte is the argument
  localparam ST_DATA = 2'd2;               // following bytes are data

  reg        sck_prev_q;
  reg [2:0]  bit_cnt_q;
  reg [6:0]  shift_in_q;
  reg [7:0]  shift_out_q;
  reg [1:0]  state_q;
  reg [7:0]  cmd_q;
  reg [7:0]  addr_q;                       // register address, or imem address
  reg        eng_q;
  reg [1:0]  sub_q;                        // byte position inside a 16/32-bit word
  reg [7:0]  hi_q;                         // first byte of an imem word
  reg [31:0] word_q;                       // TX word being built / RX word being sent

  wire sck_rise  = sck && !sck_prev_q;
  wire sck_fall  = !sck && sck_prev_q;
  wire byte_done = sck_rise && (bit_cnt_q == 3'd7);
  wire [7:0] rx_byte = {shift_in_q, mosi};

  assign reg_raddr = addr_q;
  assign miso      = cs_n ? 1'b0 : shift_out_q[7];

  // Byte the target sends next (loaded into shift_out at the falling edge
  // that starts each byte)
  reg [7:0] next_tx;
  always @(*) begin
    next_tx = 8'd0;
    if (state_q == ST_DATA) begin
      if (cmd_q == `PC_CMD_READ_RXF) next_tx = word_q[31:24];
      if (cmd_q == `PC_CMD_READ_REG) next_tx = reg_rdata;
    end
  end

  always @(posedge clk) begin
    if (!rst_n) begin
      sck_prev_q  <= 1'b0;
      bit_cnt_q   <= 3'd0;
      shift_in_q  <= 7'd0;
      shift_out_q <= 8'd0;
      state_q     <= ST_CMD;
      cmd_q       <= 8'd0;
      addr_q      <= 8'd0;
      eng_q       <= 1'b0;
      sub_q       <= 2'd0;
      hi_q        <= 8'd0;
      word_q      <= 32'd0;
      imem_we     <= 1'b0;
      imem_eng    <= 1'b0;
      imem_addr   <= 5'd0;
      imem_wdata  <= 16'd0;
      reg_we      <= 1'b0;
      reg_waddr   <= 8'd0;
      reg_wdata   <= 8'd0;
      txf_push    <= 1'b0;
      txf_eng     <= 1'b0;
      txf_data    <= 32'd0;
      rxf_pop     <= 1'b0;
      rxf_eng     <= 1'b0;
    end else begin
      sck_prev_q <= sck;
      // strobes default low
      imem_we  <= 1'b0;
      reg_we   <= 1'b0;
      txf_push <= 1'b0;
      rxf_pop  <= 1'b0;

      if (cs_n) begin
        // idle: forget any partial transaction
        bit_cnt_q   <= 3'd0;
        state_q     <= ST_CMD;
        sub_q       <= 2'd0;
        shift_out_q <= 8'd0;
      end else begin
        // ---- receive side: sample MOSI on rising edges ----
        if (sck_rise) begin
          shift_in_q <= rx_byte[6:0];
          bit_cnt_q  <= bit_cnt_q + 3'd1;
        end

        // ---- transmit side: change MISO on falling edges ----
        if (sck_fall) begin
          if (bit_cnt_q == 3'd0) shift_out_q <= next_tx;            // start of a new byte
          else                   shift_out_q <= {shift_out_q[6:0], 1'b0};
        end

        // ---- a complete byte arrived ----
        if (byte_done) begin
          case (state_q)
            ST_CMD: begin
              cmd_q   <= rx_byte;
              state_q <= ST_ARG;
            end

            ST_ARG: begin
              state_q <= ST_DATA;
              sub_q   <= 2'd0;
              addr_q  <= (cmd_q == `PC_CMD_WRITE_IMEM) ? {3'd0, rx_byte[4:0]} : rx_byte;
              eng_q   <= (cmd_q == `PC_CMD_WRITE_IMEM) ? rx_byte[7] : rx_byte[0];
              if (cmd_q == `PC_CMD_READ_RXF) begin
                // take one word from the selected RX FIFO (0 if it is empty)
                word_q  <= rx_byte[0] ? (rxf_empty[1] ? 32'd0 : rxf_data1)
                                      : (rxf_empty[0] ? 32'd0 : rxf_data0);
                rxf_pop <= !rxf_empty[rx_byte[0]];
                rxf_eng <= rx_byte[0];
              end
            end

            default: begin  // ST_DATA
              case (cmd_q)
                `PC_CMD_WRITE_IMEM: begin
                  if (sub_q[0] == 1'b0) begin
                    hi_q <= rx_byte;
                  end else begin
                    imem_we    <= 1'b1;
                    imem_eng   <= eng_q;
                    imem_addr  <= addr_q[4:0];
                    imem_wdata <= {hi_q, rx_byte};
                    addr_q     <= {3'd0, addr_q[4:0] + 5'd1};
                  end
                  sub_q <= {1'b0, ~sub_q[0]};
                end
                `PC_CMD_WRITE_REG: begin
                  reg_we    <= 1'b1;
                  reg_waddr <= addr_q;
                  reg_wdata <= rx_byte;
                  addr_q    <= addr_q + 8'd1;
                end
                `PC_CMD_WRITE_TXF: begin
                  word_q <= {word_q[23:0], rx_byte};
                  sub_q  <= sub_q + 2'd1;
                  if (sub_q == 2'd3) begin
                    txf_push <= 1'b1;
                    txf_eng  <= eng_q;
                    txf_data <= {word_q[23:0], rx_byte};
                  end
                end
                `PC_CMD_READ_RXF: word_q <= {word_q[23:0], 8'd0};   // next byte to send
                `PC_CMD_READ_REG: addr_q <= addr_q + 8'd1;
                default: ;                                          // unknown command: ignore
              endcase
            end
          endcase
        end
      end
    end
  end

endmodule
