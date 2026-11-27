# AI tool usage

Disclosure required by the Jane Street Protocol Emulator ASIC Competition. One dated line per substantial
piece of AI-assisted work: what was generated, and how it was verified.

| Date | Tool | What | How verified |
|---|---|---|---|
| 2026-11-28 | Claude Code (Claude Opus 5.5) | Checked the development environment; wrote `scripts/setup_wsl.sh` (WSL toolchain installer); diagnosed the OSS CAD Suite `vvp` / cocotb Python clash | Script run by the author; smoke test of lint, synthesis and cocotb simulation passed |
| 2026-11-28 | Claude Code (Claude Opus 5.5) | M0 placeholder: counter in `src/project.v`, `test/test.py`, `info.yaml` and `docs/info.md` edits | Verilator `-Wall` clean; cocotb test passes locally (300 cycles incl. wrap); GDS/precheck result: see the GitHub Actions run |
