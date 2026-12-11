#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# PinCore toolchain setup for WSL2 Ubuntu 24.04 (cocotb 2.1.0 also runs on 26.04 / Python 3.14).
# Installs: build tools, OSS CAD Suite (pinned), Python venv with cocotb/pytest
# (same pins as the Tiny Tapeout IHP template), KLayout.
# Safe to re-run: skips steps that are already done.
# Run inside Ubuntu:  bash /mnt/d/DOCUMENTSS/VLSI-PROJECT/setup_wsl.sh
set -euo pipefail

OSS_DATE="2026-11-27"                      # OSS CAD Suite release tag (pinned)
OSS_FILE="oss-cad-suite-linux-x64-${OSS_DATE//-/}.tgz"
OSS_URL="https://github.com/YosysHQ/oss-cad-suite-build/releases/download/${OSS_DATE}/${OSS_FILE}"
TOOLS="$HOME/tools"
VENV="$HOME/venvs/pincore"
COCOTB_VER="2.1.0"                         # = test/requirements.txt (Tiny Tapeout template pin, D10)
PYTEST_VER="8.4.2"

echo "==> [1/4] apt packages (needs your sudo password)"
# iverilog comes from apt, NOT from OSS CAD Suite, for cocotb simulations:
#  - the suite's vvp wrapper forces its own bundled Python 3.11 (PYTHONHOME + private
#    ld-linux), so cocotb installed in our venv fails with "No module named 'pygpi'";
#  - Tiny Tapeout's CI (test.yaml) also uses apt iverilog, so local == CI.
# /usr/bin comes before the suite on PATH (suite is appended below), so apt's wins.
sudo apt-get update
sudo apt-get install -y build-essential make git curl ca-certificates \
    python3-venv python3-pip python3-dev klayout iverilog

echo "==> [2/4] OSS CAD Suite ${OSS_DATE}"
mkdir -p "$TOOLS"
if [ -x "$TOOLS/oss-cad-suite/bin/yosys" ]; then
    echo "    already installed, skipping"
else
    curl -L --fail -o "$TOOLS/$OSS_FILE" "$OSS_URL"
    tar -xzf "$TOOLS/$OSS_FILE" -C "$TOOLS"
    rm -f "$TOOLS/$OSS_FILE"
    echo "$OSS_DATE" > "$TOOLS/oss-cad-suite/PINCORE_VERSION"
fi
# Append (not prepend) to PATH so Ubuntu's/venv's python3 wins over the suite's bundled one.
if ! grep -q 'oss-cad-suite/bin' "$HOME/.bashrc"; then
    echo 'export PATH="$PATH:$HOME/tools/oss-cad-suite/bin"' >> "$HOME/.bashrc"
fi
export PATH="$PATH:$TOOLS/oss-cad-suite/bin"

echo "==> [3/4] Python venv at $VENV"
if [ ! -d "$VENV" ]; then
    python3 -m venv "$VENV"
fi
"$VENV/bin/pip" install --upgrade pip
"$VENV/bin/pip" install "cocotb==${COCOTB_VER}" "pytest==${PYTEST_VER}"
if ! grep -q 'venvs/pincore' "$HOME/.bashrc"; then
    echo 'source "$HOME/venvs/pincore/bin/activate"' >> "$HOME/.bashrc"
fi

echo "==> [4/4] Versions (saved to ~/pincore-toolchain-versions.txt)"
{
    echo "date: $(date -I)"
    echo "os: $(lsb_release -ds)"
    echo "oss-cad-suite: $OSS_DATE"
    echo "yosys: $(yosys -V)"
    echo "iverilog: $(iverilog -V 2>&1 | head -1) [$(command -v iverilog)]"
    echo "verilator: $(verilator --version)"
    echo "sby: $(command -v sby >/dev/null && echo present || echo MISSING)"
    echo "gtkwave: $(command -v gtkwave >/dev/null && echo present || echo MISSING)"
    echo "python: $("$VENV/bin/python" --version)"
    echo "cocotb: $("$VENV/bin/python" -c 'import cocotb; print(cocotb.__version__)')"
    echo "pytest: $("$VENV/bin/pytest" --version 2>&1)"
    echo "make: $(make --version | head -1)"
    echo "klayout: $(klayout -v 2>/dev/null || echo MISSING)"
} | tee "$HOME/pincore-toolchain-versions.txt"

echo "==> Done. Open a new Ubuntu terminal (or run: source ~/.bashrc)."
