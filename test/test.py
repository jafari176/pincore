# SPDX-FileCopyrightText: © 2024 Tiny Tapeout, © 2026 Syed Ali Hussnain Jafari
# SPDX-License-Identifier: Apache-2.0
"""PinCore system tests (ISA draft v0).

The host model loads programs over the real SPI pins, the engines run them, and
independent Python protocol models check what appears on the output pins. Only
chip pins are used, so these also run as the gate-level test (GATES=yes).
"""

import cocotb
from cocotb.triggers import ClockCycles, ReadOnly

from pincore_tb import (
    ISA_CHECK, ISA_CHECK_EXPECT, P, REG, SPI_MODE0, UART_RX, UART_TX,
    SpiTargetModel, bit, irq, jmp, pull, set_, start, uart_div, uart_receive, uart_send, wait,
)


@cocotb.test()
async def test_reset_and_registers(dut):
    """After reset: all uio pins are inputs, ID/version readable, config registers read back."""
    host, _ = await start(dut)
    await ReadOnly()
    assert int(dut.uio_oe.value) == 0, "uio pins must be inputs after reset"
    assert int(dut.uo_out.value) == 0
    await ClockCycles(dut.clk, 1)

    assert await host.read_reg(REG["CHIP_ID"], 2) == [0x50, 0x01]
    assert await host.read_reg1(REG["STATUS"]) == 0xAA, "both engines: TX and RX FIFO empty"

    await host.write_reg(REG["E1_BASE"] + 3, 0x5A, 0xC3)          # E1 OUT_CFG, SET_CFG
    assert await host.read_reg(REG["E1_BASE"] + 3, 2) == [0x5A, 0xC3]
    await host.write_reg(REG["IRQ_MASK"], 0x81)
    assert await host.read_reg1(REG["IRQ_MASK"]) == 0x81


@cocotb.test()
async def test_isa_selfcheck(dut):
    """Every instruction class runs; results come back through the RX FIFO."""
    host, _ = await start(dut)
    await host.load_program(0, ISA_CHECK)
    await host.configure(0, out_right=True, in_right=False, pull_thresh=16)
    await host.ctrl(enable_mask=0b01)
    first = await host.read_rx_words(0, 4)       # FIFO is 4 deep: engine blocks on the 5th push
    await host.write_txf(0, 0x12345678)
    rest = await host.read_rx_words(0, 3)
    got = first + rest
    assert got == ISA_CHECK_EXPECT, [hex(v) for v in got]
    assert await host.read_reg1(REG["IRQ"]) == 0, "WAIT IRQ must clear the flag it consumed"
    state = await host.read_reg1(REG["E0_BASE"] + 8)
    assert state & 0x1F == 27, f"engine should be parked at 27, PC = {state & 0x1F}"


@cocotb.test()
async def test_uart_tx_two_baud_rates(dut):
    """UART TX program; frames decoded by an independent UART model at 115200 and 1 Mbaud."""
    host, _ = await start(dut)
    await host.load_program(0, UART_TX)
    for baud in (115_200, 1_000_000):
        await host.ctrl(enable_mask=0, restart_mask=0b01)
        await host.configure(0, div=uart_div(baud), out_pins=(8, 1), set_pins=(8, 1), out_right=True)
        await host.ctrl(enable_mask=0b01)
        message = b"Hi!"
        rx = cocotb.start_soon(uart_receive(dut, out_bit=2, baud=baud, n_bytes=len(message)))
        await host.write_txf(0, *message)
        got = await rx
        assert bytes(got) == message, f"{baud} baud: {bytes(got)!r}"
        dut._log.info(f"UART TX at {baud} baud: {bytes(got)!r}")


@cocotb.test()
async def test_uart_rx(dut):
    """UART RX program; the testbench sends frames, the host reads the bytes."""
    host, ui = await start(dut)
    baud = 1_000_000
    ui.set_bit(3, 1)                                             # line idle high
    await host.load_program(0, UART_RX)
    await host.configure(0, div=uart_div(baud), in_base=8, in_right=True)
    await host.ctrl(enable_mask=0b01)
    message = b"PIN"
    await uart_send(ui, in_bit=3, baud=baud, data=message)
    words = await host.read_rx_words(0, len(message))
    assert bytes(w >> 24 for w in words) == message, [hex(w) for w in words]


@cocotb.test()
async def test_spi_controller_mode0(dut):
    """SPI controller program (side-set clock) against an SPI target model."""
    host, ui = await start(dut)
    target = SpiTargetModel(dut, ui, sck=3, mosi=4, cs=5, miso_in_bit=3, replies=[0x5A, 0xC3])
    cocotb.start_soon(target.run())
    await host.load_program(0, SPI_MODE0)
    await host.configure(0, div=(4, 0), out_pins=(10, 1), set_pins=(11, 1), in_base=8,
                         sideset_pin=9, out_right=False, in_right=False)
    await host.ctrl(enable_mask=0b01)
    await host.write_txf(0, 0xA5, 0x3C)
    words = await host.read_rx_words(0, 2)
    assert target.received == [0xA5, 0x3C], f"target got {[hex(v) for v in target.received]}"
    assert [w & 0xFF for w in words] == [0x5A, 0xC3], [hex(w) for w in words]


@cocotb.test()
async def test_pins_and_owner(dut):
    """SET PINDIRS/PINS drive uio; PIN_OWNER hands pin 0 to engine 1."""
    host, _ = await start(dut)
    await host.load_program(0, [set_(P["PINDIRS"], 0b10101), set_(P["PINS"], 0b00111), jmp("ALWAYS", 2)])
    await host.configure(0, set_pins=(0, 5))
    await host.ctrl(enable_mask=0b01)
    await ClockCycles(dut.clk, 20)
    await ReadOnly()
    assert int(dut.uio_oe.value) == 0b10101
    assert int(dut.uio_out.value) & 0b11111 == 0b00111
    await ClockCycles(dut.clk, 1)

    await host.load_program(1, [set_(P["PINDIRS"], 0), set_(P["PINS"], 0), jmp("ALWAYS", 2)])
    await host.configure(1, set_pins=(0, 1))
    await host.write_reg(REG["OWNER_LO"], 0x01)
    await host.ctrl(enable_mask=0b11)
    await ClockCycles(dut.clk, 20)
    await ReadOnly()
    assert int(dut.uio_oe.value) == 0b10100, "pin 0 now follows engine 1 (input)"
    assert int(dut.uio_out.value) & 0b111 == 0b110


@cocotb.test()
async def test_two_engines_irq(dut):
    """Engine 0 raises IRQ flags; engine 1 waits on one and toggles a pin; host IRQ line works."""
    host, _ = await start(dut)
    e0 = [pull(), irq(0), irq(7), jmp("ALWAYS", 0)]
    e1 = [wait(1, "IRQ", 0), set_(P["PINS"], 1), wait(1, "IRQ", 0), set_(P["PINS"], 0), jmp("ALWAYS", 0)]
    await host.load_program(0, e0)
    await host.load_program(1, e1)
    await host.configure(1, set_pins=(12, 1))                    # engine pin 12 = uo_out[6]
    await host.write_reg(REG["OWNER_HI"], 0x10)                   # pin 12 -> engine 1
    await host.write_reg(REG["IRQ_MASK"], 0x80)
    await host.ctrl(enable_mask=0b11)
    await ClockCycles(dut.clk, 20)
    assert bit(dut.uo_out, 6) == 0 and bit(dut.uo_out, 1) == 0

    await host.write_txf(0, 1)
    await ClockCycles(dut.clk, 20)
    assert bit(dut.uo_out, 6) == 1, "engine 1 should have seen IRQ 0"
    assert bit(dut.uo_out, 1) == 1, "host IRQ line should follow flag 7"
    await host.write_reg(REG["IRQ"], 0x80)                        # host clears flag 7
    await ClockCycles(dut.clk, 5)
    assert bit(dut.uo_out, 1) == 0

    await host.write_txf(0, 2)
    await ClockCycles(dut.clk, 20)
    assert bit(dut.uo_out, 6) == 0, "second IRQ should toggle the pin back"


@cocotb.test()
async def test_reprogram_uart_then_spi(dut):
    """The course demo: the same engine runs UART, then is reloaded with SPI."""
    host, ui = await start(dut)
    baud = 1_000_000
    await host.load_program(0, UART_TX)
    await host.configure(0, div=uart_div(baud), out_pins=(8, 1), set_pins=(8, 1), out_right=True)
    await host.ctrl(enable_mask=0b01)
    rx = cocotb.start_soon(uart_receive(dut, out_bit=2, baud=baud, n_bytes=1))
    await host.write_txf(0, ord("U"))
    assert await rx == [ord("U")]

    await host.ctrl(enable_mask=0, restart_mask=0b01)            # stop, then load new protocol
    target = SpiTargetModel(dut, ui, sck=3, mosi=4, cs=5, miso_in_bit=3, replies=[0x99])
    cocotb.start_soon(target.run())
    await host.load_program(0, SPI_MODE0)
    await host.configure(0, div=(4, 0), out_pins=(10, 1), set_pins=(11, 1), in_base=8,
                         sideset_pin=9)
    await host.ctrl(enable_mask=0b01)
    await host.write_txf(0, 0x42)
    words = await host.read_rx_words(0, 1)
    assert target.received == [0x42] and words[0] & 0xFF == 0x99
