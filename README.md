![](../../workflows/gds/badge.svg) ![](../../workflows/docs/badge.svg) ![](../../workflows/test/badge.svg) ![](../../workflows/fpga/badge.svg)

# PinCore

A reprogrammable protocol-emulator ASIC: a small I/O processor whose instruction set is specialised for
setting pins, reading pins, shifting bits and exact cycle waits. Serial protocols (UART, SPI, I2C, ...) are
**programs loaded at runtime**, not fixed hardware blocks. Target: IHP SG13CMOS5L (130 nm) via Tiny Tapeout,
8x4 tiles, 50 MHz.

**Status: RTL draft v0 (December 2026).** Two pin engines, host SPI interface and register file are
implemented and pass 8 system tests and 5 unit tests: UART TX (115200 and 1 Mbaud), UART RX, SPI controller
mode 0, two engines signalling through IRQ flags, and reprogramming one engine from UART to SPI. The ISA is a
draft that milestone M1 reviews and freezes.

![PinCore block diagram](docs/img/diag_top.png)

![UART TX waveform](docs/img/wave_uart_tx.png)

- Design: [architecture](docs/architecture.md) · [ISA](docs/isa.md) · [host protocol](docs/host_protocol.md) ·
  [decisions](docs/decisions.md)
- Results: [verification](docs/verification.md) · [PPA](docs/ppa.md) · [AI usage disclosure](docs/ai_usage.md)
- Datasheet page: [docs/info.md](docs/info.md)

### Run it

```bash
scripts/setup_wsl.sh                         # once: toolchain in WSL Ubuntu 24.04 (pinned versions)
source ~/venvs/pincore/bin/activate
verilator --lint-only -Wall -Isrc src/*.v --top-module tt_um_jafari176_pincore
(cd test/unit && python -m pytest -v)        # unit tests
(cd test && make)                            # system tests; waveform in test/tb.fst
scripts/capture_waves.sh                     # per-test waveforms + docs/img/wave_*.png
```

Licences: sources Apache-2.0 (see [LICENSE](LICENSE)); documentation CC-BY-4.0.

---

*The rest of this README is from the Tiny Tapeout template.*

## What is Tiny Tapeout?

Tiny Tapeout is an educational project that aims to make it easier and cheaper than ever to get your digital and analog designs manufactured on a real chip.

To learn more and get started, visit https://tinytapeout.com.

## Set up your Verilog project

1. Add your Verilog files to the `src` folder.
2. Edit the [info.yaml](info.yaml) and update information about your project, paying special attention to the `source_files` and `top_module` properties. If you are upgrading an existing Tiny Tapeout project, check out our [online info.yaml migration tool](https://tinytapeout.github.io/tt-yaml-upgrade-tool/).
3. Edit [docs/info.md](docs/info.md) and add a description of your project.
4. Adapt the testbench to your design. See [test/README.md](test/README.md) for more information.

The GitHub action will automatically build the ASIC files using [LibreLane](https://www.zerotoasiccourse.com/terminology/librelane/).

## Enable GitHub actions to build the results page

- [Enabling GitHub Pages](https://tinytapeout.com/faq/#my-github-action-is-failing-on-the-pages-part)

## Resources

- [FAQ](https://tinytapeout.com/faq/)
- [Digital design lessons](https://tinytapeout.com/digital_design/)
- [Learn how semiconductors work](https://tinytapeout.com/siliwiz/)
- [Join the community](https://tinytapeout.com/discord)
- [Build your design locally](https://www.tinytapeout.com/guides/local-hardening/)

## What next?

- [Submit your design to the next shuttle](https://app.tinytapeout.com/).
- Edit [this README](README.md) and explain your design, how it works, and how to test it.
- Share your project on your social network of choice:
  - LinkedIn [#tinytapeout](https://www.linkedin.com/search/results/content/?keywords=%23tinytapeout) [@TinyTapeout](https://www.linkedin.com/company/100708654/)
  - Mastodon [#tinytapeout](https://chaos.social/tags/tinytapeout) [@matthewvenn](https://chaos.social/@matthewvenn)
  - X (formerly Twitter) [#tinytapeout](https://twitter.com/hashtag/tinytapeout) [@tinytapeout](https://twitter.com/tinytapeout)
  - Bluesky [@tinytapeout.com](https://bsky.app/profile/tinytapeout.com)
