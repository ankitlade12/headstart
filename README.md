# Headstart

An earthquake early warning controller for a single building, running on QNX 8.0.

Headstart detects the first, weaker wave of an earthquake (the P wave) on a local sensor and uses the seconds before strong shaking arrives to sound the alarm, recall the elevator, unlock the exits and close the gas valve. Each action fires at its own probability threshold.

> **Research demo.** Headstart is not a certified warning system and must not be relied on to protect people.

## Status

In progress for the QNX Global Hackathon (build week Nov 30 to Dec 4, 2026). The product spec is [docs/spec.md](docs/spec.md), its design decisions are in [docs/adr/](docs/adr/), and the domain terms are in [GLOSSARY.md](GLOSSARY.md).

## Set up a Mac for QNX 8.0

The QNX host tools do not run on macOS, so the build runs in an Ubuntu Docker container and the image boots in QEMU. A setup script walks you through the steps that need a person (license, Software Center, SDP, build container):

```sh
scripts/setup-mac.sh
```

## License and data

The code is Apache 2.0, see [LICENSE](LICENSE).

Earthquake recordings come from the [OpenEEW](https://github.com/openeew/openeew) project (Grillo), licensed [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Any recordings committed to `data/` keep that license, with their attribution and a note of the changes, and are not covered by Apache 2.0.
