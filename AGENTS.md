# Agent instructions

## Project

This Home Assistant custom integration detects espresso-machine brew, steam, heat-up, and flush cycles from power measurements, and can detect a coffee grinder separately. Integration code lives in `custom_components/delonghi_dedica/`.

## Working in this repository

- Read `README.md` before changing supported hardware, setup, or detection behavior; it documents the sampling and meter requirements and the limits of untested devices.
- Keep detection thresholds and defaults in `custom_components/delonghi_dedica/parameters.yaml`, and keep the README's hardware and calibration guidance aligned with behavior.
- Before changing CI, check [pschmitt/ci-workflows](https://github.com/pschmitt/ci-workflows) for reusable components and preserve this repository's existing checks.

## Validation

- Run `uvx pytest` for the test suite.
- Run `uvx ruff check .` and `uvx ruff format --check .` for Python changes.
- CI also runs Hassfest and these Ruff checks.
