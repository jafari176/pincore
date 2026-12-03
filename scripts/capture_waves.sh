#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Run each system test on its own, keep its waveform as test/waves/<test>.{fst,vcd},
# then draw the timing diagrams into docs/img/. Needs the venv (matplotlib) and
# OSS CAD Suite (fst2vcd) on PATH. Usage: scripts/capture_waves.sh
set -euo pipefail
cd "$(dirname "$0")/../test"
mkdir -p waves
for t in test_reset_and_registers test_uart_tx_two_baud_rates test_uart_rx \
         test_spi_controller_mode0 test_two_engines_irq test_reprogram_uart_then_spi \
         test_isa_selfcheck; do
  rm -f results.xml tb.fst
  make COCOTB_TEST_FILTER="\\.${t}\$" > "waves/${t}.log" 2>&1
  grep -oE 'TESTS=[0-9]+ PASS=[0-9]+ FAIL=[0-9]+' "waves/${t}.log" | sed "s/^/${t}: /"
  cp tb.fst "waves/${t}.fst"
  fst2vcd -f "waves/${t}.fst" -o "waves/${t}.vcd" > /dev/null
done
cd ..
python scripts/plot_waves.py test/waves docs/img
