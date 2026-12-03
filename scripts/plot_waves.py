#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Draw timing diagrams (PNG) from the system-test waveforms.

Usage (from the repo root, after scripts/capture_waves.sh):
    python scripts/plot_waves.py test/waves docs/img

Reads <test>.vcd files, picks the interesting window of each test, and writes
docs/img/wave_*.png. Signals are named by their VCD path (tb.user_project...);
"path[n]" selects one bit of a vector.
"""

from __future__ import annotations

import argparse
import re
from dataclasses import dataclass, field
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

TOP = "tb.user_project"
E0 = f"{TOP}.u_e0.u_engine"
E1 = f"{TOP}.u_e1.u_engine"


# --------------------------------------------------------------------------
# Minimal VCD reader
# --------------------------------------------------------------------------
@dataclass
class Trace:
    width: int
    changes: list[tuple[int, int | None]] = field(default_factory=list)  # (time_ps, value or None for x/z)

    def value_at(self, t: int) -> int | None:
        v = None
        for ct, cv in self.changes:
            if ct > t:
                break
            v = cv
        return v


def read_vcd(path: Path) -> tuple[dict[str, Trace], int]:
    traces: dict[str, Trace] = {}
    by_id: dict[str, list[Trace]] = {}
    scope: list[str] = []
    unit_ps = 1
    t = 0
    end = 0
    in_header = True
    with path.open() as f:
        for line in f:
            s = line.strip()
            if not s:
                continue
            if in_header:
                if s.startswith("$timescale"):
                    m = re.search(r"(\d+)\s*(s|ms|us|ns|ps|fs)", s + next(f, ""))
                    if m:
                        mult = {"s": 10**12, "ms": 10**9, "us": 10**6, "ns": 10**3, "ps": 1, "fs": 1}[m.group(2)]
                        unit_ps = int(m.group(1)) * mult
                elif s.startswith("$scope"):
                    scope.append(s.split()[2])
                elif s.startswith("$upscope"):
                    scope.pop()
                elif s.startswith("$var"):
                    parts = s.split()
                    width, ident, name = int(parts[2]), parts[3], parts[4]
                    tr = Trace(width)
                    traces[".".join(scope + [name])] = tr
                    by_id.setdefault(ident, []).append(tr)
                elif s.startswith("$enddefinitions"):
                    in_header = False
                continue
            c = s[0]
            if c == "#":
                t = int(s[1:]) * unit_ps
                end = t
            elif c in "01xzXZ":
                val = None if c in "xzXZ" else int(c)
                for tr in by_id.get(s[1:], []):
                    tr.changes.append((t, val))
            elif c in "bB":
                bits, ident = s[1:].split()
                val = None if re.search("[xzXZ]", bits) else int(bits, 2)
                for tr in by_id.get(ident, []):
                    tr.changes.append((t, val))
    return traces, end


def get(traces: dict[str, Trace], spec: str) -> Trace:
    """'path' or 'path[n]' (one bit of a vector)."""
    m = re.fullmatch(r"(.+)\[(\d+)\]", spec)
    if m and m.group(1) in traces:
        src, n = traces[m.group(1)], int(m.group(2))
        out = Trace(1)
        prev = object()
        for t, v in src.changes:
            b = None if v is None else (v >> n) & 1
            if b != prev:
                out.changes.append((t, b))
                prev = b
        return out
    return traces[spec]


def edges(tr: Trace, to_value: int) -> list[int]:
    """Times where the trace changes from a known, different value to to_value.

    The first value after time 0 (from x/unknown) is not counted as an edge.
    """
    out, prev = [], None
    for t, v in tr.changes:
        if v == to_value and prev is not None and prev != to_value:
            out.append(t)
        prev = v
    return out


# --------------------------------------------------------------------------
# Drawing
# --------------------------------------------------------------------------
INK, LINE, BUS, MUTE = "#111418", "#2a66dc", "#c98a00", "#8b9099"


def draw(traces, rows, t0, t1, title, out_png, notes=(), fmt_default="hex"):
    """rows: list of (label, spec, fmt) with fmt in {'bit','hex','dec'}."""
    n = len(rows)
    fig, axes = plt.subplots(n, 1, figsize=(12, 0.62 * n + 1.3), sharex=True)
    if n == 1:
        axes = [axes]
    scale, unit = (1e6, "µs") if t1 - t0 > 2e6 else (1e3, "ns")
    for ax, (label, spec, fmt) in zip(axes, rows):
        tr = get(traces, spec)
        pts = [(t0, tr.value_at(t0))] + [(t, v) for t, v in tr.changes if t0 < t < t1] + [(t1, None)]
        segs = [(pts[i][0], pts[i + 1][0], pts[i][1]) for i in range(len(pts) - 1)]
        if fmt == "bit":
            xs, ys = [], []
            for a, b, v in segs:
                y = 0.5 if v is None else v
                xs += [a / scale, b / scale]
                ys += [y, y]
            ax.plot(xs, ys, color=LINE, lw=1.4, drawstyle="default")
            ax.set_ylim(-0.25, 1.25)
        else:
            for a, b, v in segs:
                xa, xb = a / scale, b / scale
                ax.fill_between([xa, xb], 0.1, 0.9, color=BUS if v is not None else MUTE, alpha=0.18, lw=0)
                ax.plot([xa, xb], [0.9, 0.9], color=BUS, lw=1)
                ax.plot([xa, xb], [0.1, 0.1], color=BUS, lw=1)
                ax.plot([xa, xa], [0.1, 0.9], color=BUS, lw=1)
                if v is not None and (xb - xa) > (t1 - t0) / scale / 60:
                    txt = f"{v:X}" if (fmt or fmt_default) == "hex" else str(v)
                    ax.text((xa + xb) / 2, 0.5, txt, ha="center", va="center", fontsize=7.5, color=INK, clip_on=True)
            ax.set_ylim(-0.1, 1.1)
        ax.set_yticks([])
        ax.set_ylabel(label, rotation=0, ha="right", va="center", fontsize=9, color=INK)
        for side in ("top", "right", "left"):
            ax.spines[side].set_visible(False)
        ax.grid(axis="x", color="#e3e5e9", lw=0.6)
    for t, text, row in notes:
        axes[row].annotate(text, (t / scale, 1.18 if rows[row][2] == "bit" else 1.02), fontsize=8,
                           color=INK, ha="center", va="bottom", annotation_clip=False)
    axes[-1].set_xlabel(f"time ({unit})")
    axes[-1].set_xlim(t0 / scale, t1 / scale)
    fig.suptitle(title, x=0.01, ha="left", fontsize=12, fontweight="bold", color=INK)
    fig.tight_layout()
    fig.savefig(out_png, dpi=130)
    plt.close(fig)
    print("wrote", out_png)


# --------------------------------------------------------------------------
# The figures
# --------------------------------------------------------------------------
US = 1_000_000  # ps


def fig_host_read(w: Path, out: Path):
    tr, _ = read_vcd(w / "test_reset_and_registers.vcd")
    cs = get(tr, "tb.ui_in[1]")
    t0, t1 = edges(cs, 0)[0], edges(cs, 1)[0]
    half = (t1 - t0) / 4
    notes = [(t0 + half * (i + 0.5), s, 2) for i, s in enumerate(["cmd 0x05 READ_REG", "addr 0x00", "", ""])]
    notes += [(t0 + half * (i + 0.5), s, 3) for i, s in enumerate(["", "", "0x50 CHIP_ID", "0x01 VERSION"])]
    draw(tr, [
        ("host CS_n  ui_in[1]", "tb.ui_in[1]", "bit"),
        ("host SCK  ui_in[0]", "tb.ui_in[0]", "bit"),
        ("host MOSI  ui_in[2]", "tb.ui_in[2]", "bit"),
        ("MISO  uo_out[0]", "tb.uo_out[0]", "bit"),
        ("SPI state", f"{TOP}.u_host.state_q", "dec"),
        ("register addr", f"{TOP}.u_host.addr_q", "hex"),
    ], t0 - US // 4, t1 + US // 4, "Host SPI: READ_REG 0x00 returns chip ID 0x50 and version 0x01",
        out / "wave_host_read_id.png", notes)


def fig_uart_tx(w: Path, out: Path):
    tr, _ = read_vcd(w / "test_uart_tx_two_baud_rates.vcd")
    starts = edges(get(tr, f"{E0}.pc_q"), 2)
    t0 = starts[3]                                    # 4th frame = 'H' at 1 Mbaud
    bit_ps = US
    labels = ["start"] + [f"d{i}={(0x48 >> i) & 1}" for i in range(8)] + ["stop"]
    notes = [(t0 + bit_ps * (i + 0.5), s, 0) for i, s in enumerate(labels)]
    draw(tr, [
        ("UART TX  uo_out[2]", "tb.uo_out[2]", "bit"),
        ("engine 0 PC", f"{E0}.pc_q", "dec"),
        ("X (bits left)", f"{E0}.x_q", "dec"),
        ("OSR", f"{E0}.osr_q", "hex"),
        ("tick", f"{TOP}.u_e0.u_div.tick", "bit"),
    ], t0 - bit_ps // 2, t0 + 10 * bit_ps + bit_ps // 2,
        "UART TX program: byte 'H' (0x48) at 1 Mbaud, 8 engine ticks per bit, LSB first",
        out / "wave_uart_tx.png", notes)


def fig_uart_rx(w: Path, out: Path):
    tr, _ = read_vcd(w / "test_uart_rx.vcd")
    rx = get(tr, "tb.ui_in[3]")
    t0 = edges(rx, 0)[0]
    draw(tr, [
        ("UART RX  ui_in[3]", "tb.ui_in[3]", "bit"),
        ("engine 0 PC", f"{E0}.pc_q", "dec"),
        ("ISR", f"{E0}.isr_q", "hex"),
        ("RX FIFO push", f"{E0}.rx_push", "bit"),
    ], t0 - US // 2, t0 + 11 * US, "UART RX program: byte 'P' (0x50) sampled mid-bit and pushed to the RX FIFO",
        out / "wave_uart_rx.png")


def fig_spi(w: Path, out: Path):
    tr, _ = read_vcd(w / "test_spi_controller_mode0.vcd")
    cs = get(tr, "tb.uo_out[5]")
    t0 = edges(cs, 0)[0]
    t1 = [t for t in edges(cs, 1) if t > t0][0]
    pad = (t1 - t0) // 10
    draw(tr, [
        ("CS_n  uo_out[5]", "tb.uo_out[5]", "bit"),
        ("SCK  uo_out[3] (side-set)", "tb.uo_out[3]", "bit"),
        ("MOSI  uo_out[4]", "tb.uo_out[4]", "bit"),
        ("MISO  ui_in[3]", "tb.ui_in[3]", "bit"),
        ("engine 0 PC", f"{E0}.pc_q", "dec"),
        ("ISR", f"{E0}.isr_q", "hex"),
    ], t0 - pad, t1 + pad, "SPI controller, mode 0: sends 0xA5 on MOSI, receives 0x5A on MISO",
        out / "wave_spi_mode0.png")


def fig_irq(w: Path, out: Path):
    tr, _ = read_vcd(w / "test_two_engines_irq.vcd")
    t = [t for t, v in tr[f"{TOP}.u_regs.irq_flags"].changes if v][0]
    draw(tr, [
        ("engine 0 PC", f"{E0}.pc_q", "dec"),
        ("engine 1 PC", f"{E1}.pc_q", "dec"),
        ("IRQ flags", f"{TOP}.u_regs.irq_flags", "hex"),
        ("engine 1 pin  uo_out[6]", "tb.uo_out[6]", "bit"),
        ("host IRQ  uo_out[1]", "tb.uo_out[1]", "bit"),
    ], t - 200_000, t + 400_000, "Two engines: engine 0 raises IRQ 0 and 7, engine 1 wakes and sets its pin",
        out / "wave_two_engines_irq.png")


def fig_reprogram(w: Path, out: Path):
    tr, end = read_vcd(w / "test_reprogram_uart_then_spi.vcd")
    draw(tr, [
        ("host CS_n", "tb.ui_in[1]", "bit"),
        ("imem write", f"{TOP}.u_host.imem_we", "bit"),
        ("engine 0 enable", f"{TOP}.u_regs.eng_enable[0]", "bit"),
        ("UART TX  uo_out[2]", "tb.uo_out[2]", "bit"),
        ("SPI SCK  uo_out[3]", "tb.uo_out[3]", "bit"),
        ("SPI CS_n  uo_out[5]", "tb.uo_out[5]", "bit"),
        ("engine 0 PC", f"{E0}.pc_q", "dec"),
    ], 0, end, "Reprogramming: the same engine runs UART, is reloaded over SPI, then runs SPI",
        out / "wave_reprogram.png")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("waves", type=Path)
    ap.add_argument("out", type=Path)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    for fig in (fig_host_read, fig_uart_tx, fig_uart_rx, fig_spi, fig_irq, fig_reprogram):
        fig(a.waves, a.out)


if __name__ == "__main__":
    main()
