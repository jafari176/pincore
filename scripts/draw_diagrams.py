# SPDX-License-Identifier: Apache-2.0
"""Draw the PinCore documentation diagrams (block diagrams, instruction format, flow).

Usage:  python scripts/draw_diagrams.py            # writes docs/img/diag_*.png

The diagrams are drawn from code (matplotlib) so they stay reproducible and can be
edited in review like any other source file. Coordinates are in "units"; one unit
is 0.75 inch on the page.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Polygon, Rectangle  # noqa: E402

OUT_DIR = Path(__file__).resolve().parent.parent / "docs" / "img"
SCALE = 0.75  # inches per unit
PPU = 72 * SCALE  # points per unit
DPI = 200

INK = "#1F2933"
MUTED = "#3E4C59"
LINE = "#334E68"

# (fill, edge) per block kind
KIND = {
    "chip": ("#F7F9FB", "#334E68"),
    "group": ("#FFFFFF", "#7B8794"),
    "ext": ("#EEF1F5", "#52606D"),
    "pad": ("#FFFFFF", "#52606D"),
    "sync": ("#ECEEF1", "#616E7C"),
    "host": ("#DCEBFA", "#2F6DB5"),
    "regs": ("#ECE0F8", "#7A4BB0"),
    "engbg": ("#F0FAF5", "#1E8A5F"),
    "eng": ("#D3F0E3", "#1E8A5F"),
    "core": ("#FFFFFF", "#1E8A5F"),
    "mem": ("#FFF1D6", "#B57A00"),
    "mux": ("#FBE3DD", "#C2522D"),
    "note": ("#FFFFFF", "#9AA5B1"),
}


# ----------------------------------------------------------------------------
# Drawing helpers
# ----------------------------------------------------------------------------
def canvas(w: float, h: float):
    fig = plt.figure(figsize=(w * SCALE, h * SCALE))
    ax = fig.add_axes((0, 0, 1, 1))
    ax.set_xlim(0, w)
    ax.set_ylim(0, h)
    ax.set_aspect("equal")
    ax.axis("off")
    return fig, ax


def _height(text: str | None, size: float) -> float:
    if not text:
        return 0.0
    return (text.count("\n") + 1) * size * 1.22 / PPU


def box(ax, x, y, w, h, title, sub=None, kind="eng", title_size=11.0, sub_size=8.5,
        dashed=False, title_top=False, zorder=2.0, lw=1.6, mono_sub=False):
    fill, edge = KIND[kind]
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.12",
                                fc=fill, ec=edge, lw=lw, ls=(0, (4, 3)) if dashed else "-",
                                zorder=zorder))
    family = "monospace" if mono_sub else None
    if title_top:
        ax.text(x + 0.18, y + h - 0.14, title, ha="left", va="top", fontsize=title_size,
                fontweight="bold", color=edge, zorder=zorder + 0.1)
        if sub:
            ax.text(x + 0.18, y + h - 0.2 - _height(title, title_size), sub, ha="left", va="top",
                    fontsize=sub_size, color=MUTED, zorder=zorder + 0.1, family=family)
        return
    th, sh = _height(title, title_size), _height(sub, sub_size)
    gap = 0.07 if sub else 0.0
    top = y + h / 2 + (th + gap + sh) / 2
    ax.text(x + w / 2, top, title, ha="center", va="top", fontsize=title_size, fontweight="bold",
            color=INK, zorder=zorder + 0.1, linespacing=1.1)
    if sub:
        ax.text(x + w / 2, top - th - gap, sub, ha="center", va="top", fontsize=sub_size,
                color=MUTED, zorder=zorder + 0.1, linespacing=1.15, family=family)


def _head(ax, a, b, color, lw):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=13, color=color, lw=lw,
                                 shrinkA=0, shrinkB=0, zorder=4))


def arrow(ax, pts, both=False, color=LINE, lw=1.4, dashed=False, head=True):
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    ax.plot(xs, ys, color=color, lw=lw, ls=(0, (4, 3)) if dashed else "-",
            solid_capstyle="butt", zorder=1.5)
    if head:
        _head(ax, pts[-2], pts[-1], color, lw)
    if both:
        _head(ax, pts[1], pts[0], color, lw)


def label(ax, x, y, s, ha="center", va="bottom", size=8.0, color=MUTED, weight="normal",
          style="normal", family=None):
    ax.text(x, y, s, ha=ha, va=va, fontsize=size, color=color, fontweight=weight,
            fontstyle=style, family=family, zorder=5, linespacing=1.2)


def save(fig, name: str) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUT_DIR / f"{name}.png"
    fig.savefig(path, dpi=DPI, facecolor="white")
    plt.close(fig)
    print(f"wrote {path.relative_to(OUT_DIR.parent.parent)}")


# ----------------------------------------------------------------------------
# 1. Top-level block diagram
# ----------------------------------------------------------------------------
def diag_top() -> None:
    fig, ax = canvas(17.5, 11.3)

    box(ax, 3.4, 0.3, 11.2, 10.6, "PinCore chip   ·   tt_um_jafari176_pincore   (src/project.v)",
        kind="chip", title_top=True, zorder=0.5, lw=2.0)

    # Host side
    box(ax, 0.2, 7.6, 1.7, 1.9, "Host MCU", "RP2350 on the\nTT demo board", kind="ext")
    box(ax, 3.6, 7.9, 1.3, 1.4, "pc_sync", "2 flops × 3", kind="sync", title_size=10)
    box(ax, 5.4, 7.6, 2.9, 2.0, "pc_host_spi", "SPI target (mode 0)\nCMD → ARG → DATA", kind="host")
    box(ax, 9.9, 7.6, 3.9, 2.0, "pc_regs",
        "CTRL · STATUS · PIN_OWNER\nIRQ flags + mask\nengine config (8 bytes each)", kind="regs")

    arrow(ax, [(1.9, 8.85), (3.6, 8.85)])
    label(ax, 2.65, 8.92, "SCK, CS_n, MOSI", size=7)
    label(ax, 2.65, 8.78, "ui_in[2:0]", va="top", size=7)
    arrow(ax, [(5.4, 7.75), (1.9, 7.75)])
    label(ax, 2.65, 7.82, "MISO", size=7)
    label(ax, 2.65, 7.68, "uo_out[0]", va="top", size=7)
    arrow(ax, [(4.9, 8.6), (5.4, 8.6)])
    arrow(ax, [(8.3, 8.6), (9.9, 8.6)], both=True)
    label(ax, 9.1, 8.68, "read / write", size=7.5)
    arrow(ax, [(12.9, 9.6), (12.9, 10.1), (1.05, 10.1), (1.05, 9.5)])
    label(ax, 7.0, 10.16, "host IRQ   (uo_out[1])", size=7.5)

    # Engines
    box(ax, 4.4, 0.6, 6.9, 6.0, "2 × pc_engine_slice   (identical)", kind="group", title_top=True,
        dashed=True, zorder=1.0, title_size=9.5)
    inner = [("pc_clkdiv", "16.8 divider", "sync", 1.05), ("pc_imem", "32 × 16", "mem", 1.10),
             ("TX FIFO", "4 × 32", "mem", 1.05), ("RX FIFO", "4 × 32", "mem", 1.05),
             ("pc_engine", "PC · X · Y\nOSR · ISR", "eng", 1.45)]
    for i, y0 in ((0, 3.55), (1, 0.8)):
        box(ax, 4.6, y0, 6.5, 2.45, f"pc_engine_slice  ·  engine {i}", kind="engbg", title_top=True,
            title_size=9.5)
        x = 4.8
        for title, sub, kind, w in inner:
            box(ax, x, y0 + 0.2, w, 1.5, title, sub, kind=kind, title_size=8.5, sub_size=7.5,
                zorder=3)
            x += w + 0.1

    arrow(ax, [(6.85, 7.6), (6.85, 6.6)])
    label(ax, 6.95, 7.1, "imem write · TX push · RX pop", ha="left", va="center", size=7.5)
    arrow(ax, [(10.6, 7.6), (10.6, 6.6)], both=True)
    label(ax, 10.7, 7.1, "enable · restart\nconfig · IRQ flags", ha="left", va="center", size=7.5)

    # Pin mux and input synchroniser
    box(ax, 11.9, 3.3, 2.0, 3.1, "Pin mux", "PIN_OWNER picks\nthe engine that\ndrives each pin",
        kind="mux", title_size=10, sub_size=7.5)
    box(ax, 11.9, 0.6, 2.0, 2.2, "pc_sync", "2 flops × 13\n(engine inputs)", kind="sync",
        title_size=10, sub_size=7.5)
    arrow(ax, [(11.1, 4.9), (11.9, 4.9)])
    arrow(ax, [(11.1, 2.2), (11.6, 2.2), (11.6, 3.7), (11.9, 3.7)])
    arrow(ax, [(11.9, 1.4), (11.3, 1.4)])
    label(ax, 11.6, 1.47, "pins_in", size=6.5)
    label(ax, 11.6, 1.33, "to both", va="top", size=6.5)

    # Pads
    label(ax, 16.15, 6.35, "Tiny Tapeout pads", size=8, weight="bold", color=INK)
    for y, name, direction in ((5.45, "uo_out[7:2]", "out"), (3.75, "uio_out · uio_oe", "out"),
                               (1.9, "ui_in[7:3]", "in"), (0.9, "uio_in[7:0]", "in")):
        box(ax, 15.0, y, 2.3, 0.7, name, kind="pad", title_size=8.5)
        a, b = (13.9, y + 0.35), (15.0, y + 0.35)
        arrow(ax, [a, b] if direction == "out" else [b, a])

    # Legend and notes
    label(ax, 0.25, 6.55, "Legend", ha="left", va="top", size=9, weight="bold", color=INK)
    for i, (kind, text) in enumerate((("host", "Host interface"), ("regs", "Registers / control"),
                                      ("eng", "Pin engine"), ("mem", "Flip-flop memory"),
                                      ("sync", "Synchroniser / divider"), ("mux", "Pin mux"))):
        yy = 5.95 - i * 0.45
        fill, edge = KIND[kind]
        ax.add_patch(Rectangle((0.3, yy - 0.12), 0.38, 0.26, fc=fill, ec=edge, lw=1.2))
        label(ax, 0.82, yy, text, ha="left", va="center", size=8, color=INK)
    label(ax, 0.25, 2.6, "One clock: clk (50 MHz)\nSync. reset: rst_n (active low)\n"
          "After reset: engines off,\nall uio pins are inputs", ha="left", va="top", size=7.5)

    save(fig, "diag_top")


# ----------------------------------------------------------------------------
# 2. Inside one engine slice
# ----------------------------------------------------------------------------
def diag_engine() -> None:
    fig, ax = canvas(16.4, 8.9)
    box(ax, 0.3, 0.3, 15.8, 8.3, "pc_engine_slice   ·   one engine (the chip has two)", kind="engbg",
        title_top=True, zorder=0.5, lw=2.0)

    # Left: blocks around the engine
    box(ax, 0.8, 6.4, 3.0, 1.1, "pc_clkdiv", "tick every\nDIV_INT + DIV_FRAC/256 clocks",
        kind="sync", title_size=10, sub_size=7.5)
    box(ax, 0.8, 4.2, 3.0, 1.5, "pc_imem", "32 words × 16 bits\nwritten by the host", kind="mem",
        title_size=10, sub_size=7.5)
    box(ax, 0.8, 2.3, 3.0, 1.2, "TX FIFO  4 × 32", "host → engine", kind="mem", title_size=10,
        sub_size=7.5)
    box(ax, 0.8, 0.7, 3.0, 1.2, "RX FIFO  4 × 32", "engine → host", kind="mem", title_size=10,
        sub_size=7.5)

    # The engine core
    box(ax, 4.6, 0.9, 7.5, 7.0, "pc_engine", kind="core", title_top=True, zorder=1.0, lw=2.0)
    box(ax, 5.0, 5.9, 1.4, 0.9, "PC", "5 bit", title_size=10, sub_size=7.5)
    box(ax, 6.9, 5.6, 2.3, 1.5, "Decode", "opcode · delay\noperand", title_size=10, sub_size=7.5)
    box(ax, 9.5, 5.6, 2.2, 1.5, "Delay + stall", "4-bit counter\nretry if blocked", title_size=10,
        sub_size=7.5)
    box(ax, 5.0, 3.8, 1.4, 0.9, "X", "32 bit", title_size=10, sub_size=7.5)
    box(ax, 6.6, 3.8, 1.4, 0.9, "Y", "32 bit", title_size=10, sub_size=7.5)
    box(ax, 8.3, 3.6, 3.4, 1.3, "Each tick: count down the delay,\nor run the instruction at PC.\n"
        "WAIT / empty PULL / full PUSH\n→ stall and retry next tick.", kind="note", dashed=True,
        title_size=7.5)
    box(ax, 5.0, 1.3, 1.8, 1.4, "OSR", "32 bit\nshifts out", title_size=10, sub_size=7.5)
    box(ax, 7.4, 1.3, 2.0, 1.4, "Pin latches", "pins_out · pins_dir\n(+ side-set bit)", kind="mux",
        title_size=10, sub_size=7.5)
    box(ax, 10.0, 1.3, 1.7, 1.4, "ISR", "32 bit\nshifts in", title_size=10, sub_size=7.5)

    # Left-side connections
    arrow(ax, [(3.8, 6.95), (4.6, 6.95)])
    label(ax, 4.2, 7.0, "tick", size=7.5)
    arrow(ax, [(5.0, 6.35), (4.25, 6.35), (4.25, 5.45), (3.8, 5.45)])
    label(ax, 4.18, 5.95, "address", ha="right", va="center", size=7)
    arrow(ax, [(3.8, 4.6), (4.5, 4.6), (4.5, 5.25), (8.05, 5.25), (8.05, 5.6)])
    label(ax, 6.0, 5.3, "instruction (16 bit)", size=7)
    arrow(ax, [(3.8, 2.5), (5.0, 2.5)])
    label(ax, 4.3, 2.55, "PULL", size=7.5, weight="bold", color=INK)
    arrow(ax, [(10.85, 1.3), (10.85, 1.08), (3.8, 1.08)])
    label(ax, 4.3, 1.13, "PUSH", size=7.5, weight="bold", color=INK)
    arrow(ax, [(6.8, 2.0), (7.4, 2.0)])
    label(ax, 7.1, 2.07, "OUT", size=7, weight="bold", color=INK)

    # Right side
    box(ax, 12.8, 5.75, 2.9, 1.2, "IRQ flags", "8 flags, shared with the\nother engine and the host",
        kind="regs", title_size=10, sub_size=7.5)
    box(ax, 12.8, 4.2, 2.9, 1.2, "Config (pc_regs)", "enable · restart · pin map\nshift dir · side-set",
        kind="regs", title_size=10, sub_size=7.5)
    box(ax, 12.8, 2.75, 2.9, 1.1, "To pin mux", "pins_out[15:0], pins_dir[15:0]", kind="mux",
        title_size=10, sub_size=7.5)
    box(ax, 12.8, 1.2, 2.9, 1.2, "pins_in[15:0]", "synchronised inputs\n(IN · WAIT PIN · JMP PIN)",
        kind="sync", title_size=10, sub_size=7.5)

    arrow(ax, [(12.8, 6.35), (11.7, 6.35)], both=True)
    label(ax, 12.25, 6.42, "IRQ", size=7)
    arrow(ax, [(12.8, 4.8), (12.1, 4.8)])
    arrow(ax, [(8.4, 2.7), (8.4, 3.3), (12.8, 3.3)])
    arrow(ax, [(12.8, 1.8), (11.7, 1.8)])
    label(ax, 12.25, 1.87, "IN", size=7, weight="bold", color=INK)

    save(fig, "diag_engine")


# ----------------------------------------------------------------------------
# 3. Instruction format
# ----------------------------------------------------------------------------
def diag_instr() -> None:
    fig, ax = canvas(16.0, 10.0)
    cw, x0 = 0.85, 1.7  # bit cell width, x of bit 15

    def bx(bit: int) -> float:  # left x of a bit cell
        return x0 + (15 - bit) * cw

    label(ax, 0.3, 9.75, "PinCore instruction word (ISA draft v0)", ha="left", va="top", size=13,
          weight="bold", color=INK)
    for b in range(16):
        label(ax, bx(b) + cw / 2, 8.75, str(b), size=8, color=MUTED)

    def field_row(y, fields, row_label):
        label(ax, x0 - 0.15, y + 0.35, row_label, ha="right", va="center", size=8.5, color=INK)
        for hi, lo, text, kind in fields:
            fill, edge = KIND[kind]
            x = bx(hi)
            w = (hi - lo + 1) * cw
            ax.add_patch(Rectangle((x, y), w, 0.7, fc=fill, ec=edge, lw=1.5, zorder=2))
            for b in range(lo, hi):  # thin bit dividers
                ax.plot([bx(b), bx(b)], [y, y + 0.12], color=edge, lw=0.8, zorder=3)
                ax.plot([bx(b), bx(b)], [y + 0.58, y + 0.7], color=edge, lw=0.8, zorder=3)
            label(ax, x + w / 2, y + 0.35, text, va="center", size=9, weight="bold", color=INK)

    field_row(8.0, [(15, 12, "opcode [15:12]", "regs"), (11, 8, "delay [11:8]", "mem"),
                    (7, 0, "operand [7:0]", "host")], "normal")
    field_row(6.9, [(15, 12, "opcode", "regs"), (11, 11, "S", "mux"), (10, 8, "delay [10:8]", "mem"),
                    (7, 0, "operand [7:0]", "host")], "side-set on")
    label(ax, bx(11) + cw / 2, 6.78, "S = side-set pin value", va="top", size=7.5)

    # Operand formats
    for xx in (bx(7), bx(0) + cw):
        ax.plot([xx, xx], [6.9, 6.05], color="#9AA5B1", lw=1.0, ls=(0, (3, 3)), zorder=1)
    label(ax, bx(7), 6.0, "Operand fields per instruction", ha="left", va="bottom", size=9,
          weight="bold", color=INK)
    rows = [
        ("1  JMP cond, addr", [(7, 5, "cond [7:5]", "host"), (4, 0, "address [4:0]", "eng")]),
        ("2  WAIT pol, src, idx", [(7, 7, "pol [7]", "mux"), (6, 5, "src [6:5]", "host"), (4, 0, "index [4:0]", "eng")]),
        ("3/4/9  IN · OUT · SET", [(7, 5, "location [7:5]", "host"), (4, 0, "n bits [4:0] (0 = 32)  /  SET: imm5", "eng")]),
        ("7  MOV dst, op, src", [(7, 5, "dst [7:5]", "host"), (4, 3, "op [4:3]", "mux"), (2, 0, "src [2:0]", "host")]),
        ("5/6  PUSH · PULL", [(7, 1, "unused", "note"), (0, 0, "blk [0]", "mux")]),
        ("8  IRQ set/clr, idx", [(7, 7, "–", "note"), (6, 6, "clr [6]", "mux"), (5, 3, "unused", "note"),
                                 (2, 0, "index [2:0]", "eng")]),
    ]
    y = 5.2
    for name, fields in rows:
        label(ax, bx(7) - 0.2, y + 0.27, name, ha="right", va="center", size=9, color=INK,
              family="monospace")
        for hi, lo, text, kind in fields:
            fill, edge = KIND[kind]
            x = bx(hi)
            w = (hi - lo + 1) * cw
            ax.add_patch(Rectangle((x, y), w, 0.55, fc=fill, ec=edge, lw=1.2, zorder=2))
            label(ax, x + w / 2, y + 0.27, text, va="center", size=8, color=INK)
        y -= 0.67

    label(ax, 0.3, 1.15, "Opcodes:  0 NOP · 1 JMP · 2 WAIT · 3 IN · 4 OUT · 5 PUSH · 6 PULL · 7 MOV · "
          "8 IRQ · 9 SET · 10–15 reserved (run as NOP)", ha="left", va="center", size=9, color=INK)
    label(ax, 0.3, 0.6, "Locations: 0 PINS · 1 X · 2 Y · 3 NULL · 4 PINDIRS · 5 PC · 6 ISR · 7 OSR"
          "      Delay d → the instruction takes 1 + d ticks", ha="left", va="center", size=9,
          color=INK)
    save(fig, "diag_instr")


# ----------------------------------------------------------------------------
# 4. RTL-to-GDS flow
# ----------------------------------------------------------------------------
def diag_flow() -> None:
    fig, ax = canvas(17.0, 6.8)
    box(ax, 0.3, 3.75, 16.4, 2.75, "", kind="group", dashed=True, zorder=0.5)
    label(ax, 0.5, 6.38, "On the laptop  (WSL Ubuntu)  ·  after every RTL change", ha="left", va="top",
          size=9.5, weight="bold", color=INK)
    box(ax, 0.3, 0.3, 16.4, 2.95, "", kind="group", dashed=True, zorder=0.5)
    label(ax, 3.3, 3.13, "GitHub Actions  ·  Tiny Tapeout flow on every git push  (IHP SG13CMOS5L PDK)",
          ha="left", va="top", size=9.5, weight="bold", color=INK)

    top = [("RTL", "Verilog-2005\nsrc/*.v", "ext"), ("Lint", "Verilator -Wall", "sync"),
           ("Simulate", "Icarus Verilog\n+ cocotb tests", "host"), ("Inspect", "GTKWave\nwaveforms", "note")]
    x = 0.6
    prev = None
    for t, s, k in top:
        box(ax, x, 4.0, 3.3, 1.6, t, s, kind=k, title_size=10.5, sub_size=8)
        if prev is not None:
            arrow(ax, [(prev, 4.8), (x, 4.8)])
        prev = x + 3.3
        x += 4.0

    bottom = [("Synthesis", "Yosys → IHP\nstandard cells", "host"),
              ("Floorplan +\nplacement", "OpenROAD\n(LibreLane)", "eng"),
              ("Clock tree +\nrouting", "OpenROAD\n(LibreLane)", "eng"),
              ("Sign-off", "STA timing\nDRC · LVS", "regs"),
              ("GDS +\nprecheck", "Tiny Tapeout\nacceptance", "mux"),
              ("Gate-level sim", "same cocotb tests\nGATES=yes", "host")]
    x = 0.6
    prev = None
    for t, s, k in bottom:
        box(ax, x, 0.6, 2.3, 1.8, t, s, kind=k, title_size=10, sub_size=8)
        if prev is not None:
            arrow(ax, [(prev, 1.5), (x, 1.5)])
        prev = x + 2.3
        x += 2.68

    arrow(ax, [(1.9, 4.0), (1.9, 2.4)])
    label(ax, 2.0, 3.45, "git push", ha="left", va="center", size=8.5, weight="bold", color=INK)
    save(fig, "diag_flow")


# ----------------------------------------------------------------------------
# 5. Host SPI state machine
# ----------------------------------------------------------------------------
def diag_host_fsm() -> None:
    fig, ax = canvas(14.0, 6.2)
    label(ax, 0.3, 5.95, "pc_host_spi: command state machine", ha="left", va="top", size=12,
          weight="bold", color=INK)
    states = [(0.4, "CS_n high", "held in reset", "note"), (3.9, "ST_CMD", "receive\ncommand byte", "host"),
              (7.4, "ST_ARG", "receive\nargument byte", "host"),
              (10.9, "ST_DATA", "data bytes\n(write or read)", "host")]
    for x, t, s, k in states:
        box(ax, x, 2.5, 2.6, 1.6, t, s, kind=k, title_size=10.5, sub_size=8)
    arrow(ax, [(3.0, 3.3), (3.9, 3.3)])
    label(ax, 3.45, 3.38, "CS_n ↓", size=8)
    arrow(ax, [(6.5, 3.3), (7.4, 3.3)])
    label(ax, 6.95, 3.38, "8 bits", size=8)
    arrow(ax, [(10.0, 3.3), (10.9, 3.3)])
    label(ax, 10.45, 3.38, "8 bits", size=8)
    arrow(ax, [(11.8, 4.1), (11.8, 4.75), (12.6, 4.75), (12.6, 4.1)])
    label(ax, 12.2, 4.82, "next byte (address auto-increments)", size=8)

    # CS_n high returns to reset from any state
    for x in (5.2, 8.7, 12.2):
        ax.plot([x, x], [2.5, 1.6], color=LINE, lw=1.3, ls=(0, (4, 3)), zorder=1.5)
    arrow(ax, [(12.2, 1.6), (1.7, 1.6), (1.7, 2.5)], dashed=True)
    label(ax, 7.0, 1.52, "CS_n ↑ at any time → back to reset (a broken transaction cannot hang it)",
          va="top", size=8)
    label(ax, 0.3, 0.75, "Oversampled with the system clock: SCK, CS_n and MOSI pass through pc_sync; "
          "rising SCK edge → sample MOSI, falling edge → shift MISO.\nNeeds SCK ≤ clk / 8 (about 6 MHz at "
          "50 MHz). Commands: 01 WRITE_IMEM · 02 WRITE_REG · 03 WRITE_TXF · 04 READ_RXF · 05 READ_REG",
          ha="left", va="center", size=8, color=MUTED)
    save(fig, "diag_host_fsm")


# ----------------------------------------------------------------------------
# 6. Two-flop synchroniser
# ----------------------------------------------------------------------------
def _flop(ax, x, y, name):
    box(ax, x, y, 1.6, 1.8, "", kind="sync")
    label(ax, x + 0.12, y + 1.3, "D", ha="left", va="center", size=9, color=INK, weight="bold")
    label(ax, x + 1.48, y + 1.3, "Q", ha="right", va="center", size=9, color=INK, weight="bold")
    label(ax, x + 0.8, y + 0.85, name, va="center", size=10, color=INK, weight="bold")
    ax.add_patch(Polygon([(x, y + 0.2), (x + 0.22, y + 0.35), (x, y + 0.5)], closed=True, fc="none",
                         ec=INK, lw=1.2, zorder=3))


def diag_sync() -> None:
    fig, ax = canvas(12.0, 4.9)
    label(ax, 0.3, 4.7, "pc_sync: 2-flop synchroniser (on every external input)", ha="left", va="top",
          size=12, weight="bold", color=INK)
    _flop(ax, 3.2, 1.4, "FF1")
    _flop(ax, 6.4, 1.4, "FF2")
    arrow(ax, [(0.6, 2.7), (3.2, 2.7)])
    label(ax, 1.9, 2.78, "input from pad\n(not synchronised)", size=8)
    arrow(ax, [(4.8, 2.7), (6.4, 2.7)])
    label(ax, 5.6, 2.78, "may be\nmetastable", size=8, color="#C2522D")
    arrow(ax, [(8.0, 2.7), (10.9, 2.7)])
    label(ax, 9.45, 2.78, "clean 0 / 1\nto the logic", size=8, color="#1E8A5F")
    ax.plot([0.6, 6.05], [0.75, 0.75], color=LINE, lw=1.4, zorder=1.5)
    for fx in (3.2, 6.4):
        arrow(ax, [(fx - 0.35, 0.75), (fx - 0.35, 1.75), (fx, 1.75)])
    label(ax, 0.6, 0.82, "clk", ha="left", size=9, color=INK, weight="bold")
    label(ax, 4.0, 1.3, "samples the input;\nmay land mid-transition", va="top", size=7.5)
    label(ax, 7.2, 1.3, "one full clock (20 ns)\nlater: settled", va="top", size=7.5)
    label(ax, 11.7, 1.0, "Cost: 2 clocks of latency\n(written into the ISA timing rules)", ha="right",
          va="center", size=8, color=MUTED)
    save(fig, "diag_sync")


def main() -> None:
    diag_top()
    diag_engine()
    diag_instr()
    diag_flow()
    diag_host_fsm()
    diag_sync()


if __name__ == "__main__":
    main()
