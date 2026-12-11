# CLAUDE.md: PinCore project context

> Read this file fully before doing any work in this repository.
> It is the single source of truth for project background, goals, constraints, architecture direction, conventions and milestones.
> If something here conflicts with a user instruction in the session, follow the user and propose an update to this file.

---

## 1. Who you are working with

- **Owner:** Ali (Syed Ali Hussnain Jafari), final-year BS Computer Engineering student at UET Taxila, Pakistan. GitHub: `jafari176`.
- **Background:** digital logic, computer architecture, microprocessors and interfacing (UART/SPI/I2C), embedded systems, DSD (Verilog basics), DSP. Strong in Python and backend software.
- **This is his first full RTL-to-GDS chip project.** He must be able to **explain and defend every design decision**. The SMACD jury runs an "Open Defence", and the course has a viva.
  - Explain *why* in commit messages and in `docs/decisions.md`.
  - Prefer clear, readable RTL over clever RTL.
  - When you introduce a concept (clock-domain crossing, open-drain, gate-level simulation, timing slack…), add a 2–3 line explanation in the relevant doc.
  - Never leave "magic" code he can't explain.
- **Team:** may include 1–3 classmates (TBD). Keep work divisible: RTL core / host interface + assembler / verification + docs.

---

## 2. What we are building (one paragraph)

**PinCore** (working name) is a **reprogrammable protocol-emulator ASIC**. It is a tiny I/O processor whose instruction set is specialised for setting pins, reading pins, shifting bits and waiting an exact number of clock cycles. Serial protocols (UART, SPI, I2C, and later others such as WS2812, 1-Wire, JTAG, low-speed USB) are implemented **as short programs** loaded at runtime, not as fixed hardware blocks. The silicon is fixed after fabrication; the program memory is writable, so new protocols can be added after tape-out.

Target process: **IHP SG13CMOS5L, 130 nm open-source PDK**, via **Tiny Tapeout**. Full open-source flow: Yosys → OpenROAD/LibreLane → KLayout DRC/LVS → GDS.

Mental model: like the Raspberry Pi RP2040 **PIO** block. **We must not be a plain PIO clone.** See §6 for differentiators.

---

## 3. Why this project exists: three goals, one design

| Goal | What it needs | Deadline |
|---|---|---|
| **A. VLSI semester project** (UET Taxila, 7th semester) | Working RTL, verification, layout (GDS), **PPA analysis** (power, performance, area), report + presentation | Course dates TBD. Ask Ali. |
| **B. Jane Street Protocol Emulator ASIC Competition** | Public repo: RTL + tests, passing Tiny Tapeout GDS/precheck, architecture + ISA docs, assembler/toolchain + example programs, verification write-up, **disclosure of AI tools used** | **18 Jan 2027** |
| **C. SMACD 2027 Open-Source Design Challenge** (Seville, 14–17 Jun 2027) | 4-page SMACD-format paper + public repo with README (design, tools, PDK + commit, claimed results), **clean DRC and LVS reports**, reproducible flow (`make reproduce`) | **19 Feb 2027** |
| **D. Master's applications** (chip design / microelectronics, Austria/Germany) | A credible, public, well-documented RTL-to-GDS portfolio piece | Ongoing |

**Priority rule:** Goal A must never be put at risk. Build in layers: the **course core** (§9, M0–M5) first, the **competition extras** (M6+) on top.

---

## 4. Competition rules we must respect

### 4.1 Jane Street (source: blog.janestreet.com/protocol-emulator-asic-competition/)

- **Process:** IHP 130 nm CMOS5L via Tiny Tapeout. Start from the **Tiny Tapeout IHP Verilog template** (main branch targets CMOS5L). Set tiles to **`8x4`** in `info.yaml`.
- **Area:** max 8x4 = 32 tiles, each about 202 µm × 155 µm (about 1.0 mm² total). Rough budget **about 1K standard cells per tile**. Leave room for clock-tree buffers and routing, and **check timing after place-and-route, not just synthesis**.
- **Clock:** no required frequency. The demo board's RP2350 generates the clock; 60 MHz confirmed acceptable; Tiny Tapeout estimates max output toggle around 66 MHz. **Our target: 50 MHz** (closes comfortably, gives margin).
- **I/O:** 24 digital pins: `ui_in[7:0]` (in), `uo_out[7:0]` (out), `uio[7:0]` (bidirectional with per-pin OE), plus `clk`, `rst_n`, `ena`. **Demo board I/O is 3.3 V.** No analog pads.
- **Protocols:** start with UART, SPI, I2C. Stretch goals: low-speed USB, 10 Mbit Ethernet. Others welcome (JTAG, SWD, PS/2, CAN). Targets: common UART baud rates, SPI modes 0–3, I2C 100/400 kHz. Concurrency and controller + target roles are a plus.
- **Must be reprogrammable after fabrication.** "Not a UART block + SPI block + I2C block on one die."
- **Judging:** the main factor is **flexibility** (can it do protocols it was not designed for?). Also: protocols demonstrated, **unique capabilities of the architecture**, design and verification approach. **The write-up is weighted heavily.** Fewer protocols with strong architecture and verification can still win.
- **Submission contents:**
  - public repo with RTL + tests
  - passing GDS/precheck from the Tiny Tapeout flow
  - architecture + ISA documentation
  - assembler/toolchain + example programs
  - verification write-up
  - description of any **AI tools** and verification tools used
  - optional video
- **Sign-off:** clean Tiny Tapeout flow + precheck required. **Gate-level simulation strongly recommended.** If the flow exceeds the GitHub Actions 6 h limit, it may be run locally and submitted via the custom-GDS action.
- **Prize:** about 4 designs taped out on the March 2027 CMOS5L shuttle, delivered on a demo board.

### 4.2 SMACD 2027 Open-Source Design Challenge (source: call PDF in `docs/refs/`)

- Open tools only, schematic/RTL to a **DRC- and LVS-clean GDS**. Proprietary tools are allowed only to cross-check, and must be declared.
- Open PDK only. Silicon (if won) in IHP SG13G2 or SG13CMOS5L. Must fit 5 mm² including the IHP padframe.
- **Licences:** sources **Apache-2.0** (or CERN-OHL), docs **CC-BY-4.0**.
- Repo `README.md` must state: the design, tools, PDK (**with commit hash**), claimed results, plus DRC/LVS reports. The more is reproducible from a clean clone, the better the score.
- **Judging criteria:**
  - design achievement
  - **reproducibility** (they re-run it)
  - **Open Defence** (does Ali know his own flow?)
  - tool use and openness (upstream fixes count)
  - documentation and community value
- Accepted entries are presented in a special session and published in the proceedings. Reproduced entries get the **SMACD Reproducibility Seal**.
- Dates: paper + repo **19 Feb 2027**, notification 9 Apr, camera-ready 30 Apr.

### 4.3 Open items (do not assume; ask Ali)

- [ ] Instructor approval of the open-source flow for the course, and course deliverable dates
- [ ] Confirmation from SMACD organisers that the same design may also be entered to Jane Street
- [ ] Jane Street / Tiny Tapeout board shipping to Pakistan
- [ ] Team members

---

## 5. Hard design constraints

1. **Single clock domain** (`clk`). Active-low reset `rst_n`. Use synchronous logic only; no gated clocks, no latches unless deliberately inferred and documented.
2. **All external inputs are asynchronous.** Pass every `ui_in`/`uio_in` signal used by logic through a **2-flop synchroniser** (document the added latency in the ISA timing model).
3. **Synthesisable Verilog-2005** (plus the SystemVerilog subset Yosys and Icarus both accept; avoid anything else). No `initial` blocks in synthesised RTL. No `#delays` in RTL.
4. **No SRAM macros.** Program memory and FIFOs are flip-flop based (simple, portable, testable). Watch the area.
5. **Area:** fit in 8x4 tiles with **≥ 30 % headroom** after placement. Track cell count every milestone in `docs/ppa.md`.
6. **Timing:** close at **50 MHz** after place-and-route with positive slack in all corners the flow reports.
7. Top module name: **`tt_um_jafari176_pincore`** (must match `info.yaml`). Keep the Tiny Tapeout port list exactly as the template defines it.
8. Every output-enable on `uio_oe` must be driven deterministically from reset. **Reset state = all protocol pins as inputs (hi-Z).**

---

## 6. Architecture direction (DRAFT: freeze in milestone M1)

> Everything in this section is a **starting proposal**, not a spec. M1's job is to review it, change what's wrong, and freeze it in `docs/isa.md` and `docs/architecture.md`, recording each decision in `docs/decisions.md`.

### 6.1 Block overview

```
            Host (RP2350 on demo board)
                  │ SPI (target)
        ┌─────────▼──────────────────────────────────┐
        │  Host interface + register file             │
        │  (load programs, config, FIFOs, status)     │
        ├─────────────┬───────────────┬───────────────┤
        │  Engine 0   │  Engine 1     │ (Engine 2/3?) │  ← identical pin engines
        │  imem 32x16 │  imem 32x16   │               │
        │  PC + decode│  ...          │               │
        │  OSR / ISR  │               │               │
        │  X, Y regs  │               │               │
        │  clk divider│               │               │
        │  delay ctr  │               │               │
        │  TX/RX FIFO │               │               │
        ├─────────────┴───────────────┴───────────────┤
        │  Assist units (differentiators): CRC, match,│
        │  edge timestamp, (bit-stuff/NRZI stretch)   │
        ├─────────────────────────────────────────────┤
        │  Pin mux: engine pins → uo_out / uio (+OE)  │
        └─────────────────────────────────────────────┘
```

- Start with **2 engines**; consider 4 only if the area report allows.
- Engines are synchronised with each other through **IRQ flags** (set/wait), for multi-phase protocols and controller + target tests.

### 6.2 Proposed pin allocation (draft)

| Pin | Use |
|---|---|
| `ui_in[0]` | host SPI SCK |
| `ui_in[1]` | host SPI CS_n |
| `ui_in[2]` | host SPI MOSI |
| `ui_in[7:3]` | general-purpose engine inputs |
| `uo_out[0]` | host SPI MISO |
| `uo_out[1]` | status / IRQ to host |
| `uo_out[7:2]` | general-purpose engine outputs (push-pull) |
| `uio[7:0]` | engine bidirectional pins; open-drain emulation via OE (I2C, 1-Wire) |

Open question for M1: should the host interface also be reachable over the engine pins (self-hosting), or is a dedicated host SPI simpler? Default: **dedicated host SPI**.

### 6.3 Draft instruction format (16-bit; not final)

```
[15:12] opcode   (16 slots)
[11:8]  delay    (0–15 extra cycles after the instruction; optionally the top bit = side-set value)
[7:0]   operand
```

Candidate opcodes:

| Op | Meaning |
|---|---|
| `NOP` | Do nothing (delay only) |
| `SET` | pins / pindirs / X / Y ← imm |
| `OUT` | Shift n bits from OSR to pins / X / Y / pindirs |
| `IN` | Shift n bits from pins / X / Y into ISR |
| `PULL` | TX FIFO → OSR (block / non-block) |
| `PUSH` | ISR → RX FIFO |
| `WAIT` | pin level / edge, IRQ flag |
| `JMP` | always, X==0, X--!=0, Y--!=0, pin, OSR-empty → addr (5-bit) |
| `MOV` | Register-to-register (optionally invert / bit-reverse) |
| `IRQ` | set / clear / wait inter-engine flag |
| `CRC` | Feed n bits into the CRC assist unit (differentiator) |
| `MATCH` | Stall until ISR == compare register (differentiator) |
| `TSTAMP` | Capture free-running counter on edge into RX FIFO (differentiator) |

Per-engine configuration registers (written by the host):

- clock divider (16.8 fractional)
- pin base and count for SET/OUT/IN
- side-set pin
- shift direction (LSB/MSB first)
- autopull/autopush thresholds
- wrap addresses

### 6.4 Differentiators (what makes us *not* a PIO clone)

Pick at least two and do them well:

1. **Protocol-assist units:** configurable CRC (polynomial + init via config), plus a bit-stuffing/NRZI helper. These are the stepping stone to **low-speed USB** (stretch goal).
2. **Analyser features:** `MATCH` (wait for a byte pattern) and `TSTAMP` (edge timestamping). The chip can then *observe* protocols, not just generate them.
3. **Controller + target concurrency:** e.g. engine 0 = I2C controller, engine 1 = I2C target, on the same chip, as a self-test.
4. **Verification depth:** a Python **ISS (instruction-set simulator)** as a golden reference, with **differential random testing** of RTL vs ISS. Optional SymbiYosys properties.
5. **"Unplanned protocol" demo:** e.g. WS2812 LED or 1-Wire, written *after* the RTL freeze to prove post-fab flexibility.

### 6.5 Host protocol (draft; freeze in M1 into `docs/host_protocol.md`)

SPI mode 0, MSB first. Command byte, then payload. Commands:

- write imem (engine, addr, data16)
- write config register
- write TX FIFO
- read RX FIFO
- read status
- enable/disable/restart engine(s)
- read chip ID / version register

---

## 7. Repository layout

Start from the Tiny Tapeout IHP Verilog template, then add the directories marked *(add)*.

```
.
├── CLAUDE.md                ← this file
├── README.md                ← public face: what, why, results, how to reproduce (SMACD requirements)
├── LICENSE                  ← Apache-2.0 (sources); docs are CC-BY-4.0, stated in README
├── info.yaml                ← Tiny Tapeout metadata (top module, tiles: "8x4", clock_hz, pinout)
├── docs/
│   ├── info.md              ← Tiny Tapeout datasheet page (template)
│   ├── architecture.md      (add)
│   ├── isa.md               (add) instruction encoding + cycle-exact timing
│   ├── host_protocol.md     (add)
│   ├── verification.md      (add) strategy, coverage, results
│   ├── decisions.md         (add) ADR-style log: date, decision, alternatives, why
│   ├── ppa.md               (add) area/cell count, fmax/slack, power per milestone
│   ├── ai_usage.md          (add) REQUIRED by Jane Street: which AI tools, for what
│   └── refs/                (add) competition calls, datasheets
├── src/
│   ├── project.v            ← tt_um_jafari176_pincore (top, pin mux only)
│   ├── pc_host_spi.v        (add)
│   ├── pc_regs.v            (add)
│   ├── pc_engine.v          (add)
│   ├── pc_engine_slice.v    (added Dec 2026) engine + clkdiv + imem + TX/RX FIFO wrapper
│   ├── pc_defs.vh           (added Dec 2026) every encoding; mirrored by sw/pcasm/isa.py
│   ├── pc_imem.v            (add)
│   ├── pc_fifo.v            (add)
│   ├── pc_clkdiv.v          (add)
│   ├── pc_sync.v            (add) 2-flop synchroniser
│   ├── pc_assist_crc.v      (add, M6)
│   └── config.json          ← LibreLane/flow config from template
├── sw/                      (add)
│   ├── pcasm/               assembler (Python, CLI: `pcasm prog.pcs -o prog.hex`)
│   ├── iss/                 Python instruction-set simulator (golden model)
│   └── programs/            uart_tx.pcs, uart_rx.pcs, spi_m0..m3.pcs, i2c_ctrl.pcs, ws2812.pcs …
├── test/
│   ├── Makefile             ← template cocotb Makefile (supports GATES=yes)
│   ├── tb.v                 ← template testbench wrapper
│   ├── test.py              system tests through the pins (also the GL test)
│   ├── pincore_tb.py        host SPI driver, UART/SPI target models, programs (models/ split later)
│   └── unit/                pytest + cocotb runner unit tests per leaf block, ISA sync check
├── scripts/                 setup_wsl.sh, capture_waves.sh, plot_waves.py (waveform PNGs)
└── formal/                  (optional) SymbiYosys properties
```

---

## 8. Toolchain and commands

**Environment:** Windows 11 + **WSL2 Ubuntu 24.04** (distro image on D:, repo at `~/pincore`), VS Code with the WSL extension. Set up with `scripts/setup_wsl.sh`, which pins versions and logs them to `~/pincore-toolchain-versions.txt`:
- **OSS CAD Suite 2026-11-27** in `~/tools/oss-cad-suite` (appended to `PATH`): Yosys, Verilator, GTKWave, SymbiYosys.
- **Icarus Verilog 12.0 from apt**, *not* the suite's copy. The suite's `vvp` forces its own Python 3.11, which breaks cocotb in our venv (`No module named 'pygpi'`). Tiny Tapeout CI uses apt iverilog too. See `docs/decisions.md` D2.
- Python venv `~/venvs/pincore` (Python 3.12, or 3.14 on Ubuntu 26.04): `cocotb==2.1.0`, `pytest==8.4.2` (same pins as `test/requirements.txt`, which follows the Tiny Tapeout template; see `docs/decisions.md` D10).
- **KLayout** 0.28 (apt) for viewing GDS.

The full ASIC flow runs in **GitHub Actions** via the Tiny Tapeout template. The IIC-OSIC-TOOLS Docker image (about 20 GB) is **not** used: the disk is too small.

Common commands (adjust if the template differs; update this list when you find the real ones):

```bash
# lint
verilator --lint-only -Wall -Isrc src/*.v --top-module tt_um_jafari176_pincore

# RTL simulation (cocotb, Icarus)
cd test && make            # waveform in test/tb.vcd (or .fst) → open with gtkwave

# gate-level simulation (after downloading the gate-level netlist from the GDS action)
cd test && make clean && GATES=yes make

# assembler
python -m sw.pcasm sw/programs/uart_tx.pcs -o build/uart_tx.hex

# ISS
python -m sw.iss build/uart_tx.hex --cycles 2000 --vcd build/uart_tx_iss.vcd
```

The hardening flow (synthesis → P&R → GDS → precheck) runs on `git push` via `.github/workflows/gds.yaml` from the template. Download artifacts: GDS, reports (cell count, timing, utilisation), 2D/3D views.

---

## 9. Milestones (dates are targets; Ali confirms the course dates)

| ID | By | Deliverable | Done when |
|---|---|---|---|
| **M0** | 2 Dec 2026 | Env + template repo + trivial design hardened | GitHub Action produces GDS and passes precheck for a counter in 8x4 tiles |
| **M1** | 6 Dec | **Architecture + ISA + host protocol frozen** | `docs/isa.md`, `docs/architecture.md`, `docs/host_protocol.md` reviewed by Ali; ISS + assembler skeleton run `uart_tx` in Python |
| **M2** | 16 Dec | Single engine RTL + host SPI loader | cocotb: host loads `uart_tx`, pin output decoded by UART model at ≥2 baud rates |
| **M3** | 23 Dec | UART RX, SPI controller modes 0–3 | cocotb tests pass; RTL vs ISS differential test running |
| **M4** | 30 Dec | I2C controller (open-drain via OE), 2nd engine, IRQ sync | I2C write/read to model target at 100 & 400 kHz; two engines concurrent |
| **M5** | 8 Jan 2027 | **Hardening + PPA** (= course core complete) | Precheck passes, timing closed at 50 MHz, `docs/ppa.md` filled, gate-level sim passes |
| **M6** | 14 Jan | Differentiators (§6.4) + "unplanned" protocol demo | At least 2 differentiators tested; WS2812 or 1-Wire program written after RTL freeze |
| **M7** | 18 Jan | **Jane Street submission** | Write-up, docs, AI-usage disclosure, repo public, video optional |
| **M8** | 19 Feb | **SMACD submission** | 4-page paper, `make reproduce` from clean clone, DRC/LVS reports in repo, README per §4.2 |

Ali has other commitments in the first half of December: keep M0–M1 small and well-defined.

**Course deliverables map:** proposal ← M1 docs; mid-term ← M2/M3 waveforms; final report/presentation ← M5 (+ M6 if ready). The presentation must show:

- block diagram and ISA
- simulation waveforms of real frames
- GDS layout picture
- PPA table
- area comparison vs a fixed-function UART
- live "reprogram → different protocol" demo (in simulation)

---

## 10. Verification strategy

1. **Unit tests** per module (FIFO, clock divider, synchroniser, host SPI) in cocotb.
2. **Protocol tests:** assemble a program → load via the host SPI model → run → decode pins with an independent Python protocol model (UART decoder, SPI target, I2C target with ACK/NACK, clock stretching later).
3. **Golden model:** the Python ISS executes the same hex. Compare **cycle-by-cycle pin traces** RTL vs ISS on directed and **random programs** (constrained random instruction streams).
4. **Gate-level simulation** of key tests on the post-synthesis netlist (`GATES=yes`).
5. **Formal (optional):** SymbiYosys properties, e.g. FIFO never over/underflows, PC always < imem size, OE is low after reset.
6. Every test is runnable with one command and in CI. Record results in `docs/verification.md`.

**Definition of done for any RTL change:** lint clean (Verilator `-Wall`, no new warnings), all cocotb tests pass, ISS still matches, `docs/` updated if behaviour changed.

---

## 11. Coding conventions

- **Files:** one module per file; module name = file name; prefix `pc_`.
- **Naming:** `snake_case`; `_n` for active-low; `_q` for registers / `_d` for next-state where useful; parameters in `UPPER_CASE`.
- **Sequential logic:** `always @(posedge clk)` with synchronous reset on `!rst_n`. Combinational logic: `always @(*)` with default assignments first (no inferred latches).
- **Header comment** in every module: purpose, ports, timing notes (latency in cycles).
- **No magic numbers:** opcodes and field positions come from a single `pc_defs.vh` include, mirrored by `sw/pcasm/isa.py`. **Keep these two in sync**; a test should check this.
- **Python:** typed, `black`-formatted, small functions, CLI via `argparse`.
- **Commits:** small, imperative subject, body explains *why*. Never commit generated build outputs except deliberately published reports.

---

## 12. Rules for AI agents in this repo

1. **Read before writing.** Check `docs/decisions.md` and `docs/isa.md` before changing behaviour. Do not silently change the ISA, pinout or host protocol: propose the change, record it as a decision, then implement.
2. **Run the tests** after every RTL or assembler change, and report the actual results. Never claim something passes without running it.
3. **Stay inside constraints** (§5). If a feature threatens area or timing, say so with numbers and propose a smaller alternative.
4. **Teach as you go.** Ali must defend this design in a viva and in front of the SMACD jury. Keep explanations short and concrete, and put durable ones in `docs/`.
5. **Log AI usage.** Append a dated line to `docs/ai_usage.md` for substantial AI-generated work (what was generated, how it was verified). Jane Street requires this disclosure.
6. **Keep it reproducible.** Any new tool or step goes into the Makefile/README with pinned versions (PDK commit, tool versions).
7. **Licences:** new source files carry an SPDX header `// SPDX-License-Identifier: Apache-2.0`. Docs are CC-BY-4.0.
8. **Ask, don't guess,** on the open items in §4.3 and on anything that changes scope.

---

## 13. Glossary (for Ali and new teammates)

| Term | Meaning |
|---|---|
| **Bit-banging** | Generating a protocol by toggling pins under program control instead of using a fixed peripheral. |
| **Tiny Tapeout (TT)** | Shared-chip service: many small designs on one die, built from a GitHub template; flow runs in GitHub Actions. |
| **Tile** | TT unit of area (about 202 × 155 µm on IHP, about 1K cells). |
| **PDK** | Process Design Kit: design rules, transistor models, standard cells, I/O cells for a specific fab process. |
| **IHP SG13CMOS5L** | IHP's (Germany) 130 nm CMOS-only open-source process used by this competition. |
| **GDS** | Final layout file (polygons per layer) used to make the masks. |
| **DRC / LVS** | Design Rule Check (manufacturability) / Layout vs Schematic (layout matches netlist). |
| **Precheck** | TT's automatic acceptance checks (DRC, LVS, pin/area rules). |
| **Gate-level simulation (GLS)** | Re-running tests on the synthesised gate netlist to catch synthesis/RTL mismatches. |
| **PPA** | Power, Performance (fmax/slack), Area. |
| **ISS** | Instruction-Set Simulator: our Python golden model of the engine. |
| **OSR / ISR** | Output / Input Shift Register of an engine. |
| **Open-drain** | Pin only pulls low or releases (hi-Z); emulated by driving 0 and toggling OE. Required for I2C. |
| **Side-set** | Driving an extra pin (e.g. SPI clock) in the same instruction as a data operation. |

---

## 14. References

- Jane Street competition: https://blog.janestreet.com/protocol-emulator-asic-competition/
- SMACD 2027 Open-Source Design Challenge call: `docs/refs/SMACD2027-Open-Source-Design-Challenge-Call.pdf`; contact info@smacd-conference.org
- Tiny Tapeout: https://tinytapeout.com (templates, FAQ, specs, IHP shuttles)
- IHP Open PDK: https://github.com/IHP-GmbH/IHP-Open-PDK
- RP2040 datasheet, PIO chapter (prior art to understand and differ from): https://datasheets.raspberrypi.com/rp2040/rp2040-datasheet.pdf
- cocotb: https://docs.cocotb.org
- Protocol specs: NXP UM10204 (I2C), Motorola SPI block guide, WS2812 datasheet

---

*Last updated: 28 Nov 2026. Update §4.3 open items and §9 dates as they are confirmed.*
