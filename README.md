<p align="center">
  <a href="https://my.home-assistant.io/redirect/marketplace_repository/?owner=pschmitt&amp;repository=homeassistant-delonghi-dedica&amp;category=integration"><img src="https://my.home-assistant.io/badges/marketplace_repository.svg" alt="Open this integration in Home Assistant Marketplace"></a>
</p>

<h1 align="center">De'Longhi Dedica for Home Assistant</h1>

<p align="center">Identify espresso-machine cycles and grinder runs from power measurements.</p>

Developed for the De'Longhi Dedica EC 685.M and KG520.M grinder. Brew/steam
separation requires a coherent power meter and a roughly 1 Hz feed; the
grinder can use a conventional power sensor. Other devices are untested.

## Features

- **Cycle detection:** Classify brews, steam, heat-up and flush from heater and pump signatures. See [Hardware and setup](docs/hardware-and-setup.md) and [Cycle detection](docs/cycle-detection.md).
- **Water and maintenance:** Estimate tank usage and learn intervals between user-reported descaling warnings. See [Water and descaling](docs/water-and-descaling.md).
- **Grinder monitoring:** Track runs and estimate bean use with a separate power sensor. See [Grinder and cards](docs/grinder-and-cards.md).
- **Dashboard cards:** Show espresso-machine and grinder state in full, compact or tile views.

## Install

Use the Marketplace badge above on Home Assistant 2026.11 or later to add this
repository as a custom integration. On older versions, add it as a HACS
custom repository of type **Integration**. Install and restart Home Assistant.
The badge does not imply a public catalog listing. For manual installation,
copy `custom_components/delonghi_dedica/` into Home Assistant's
`custom_components/` directory and restart.

## Quick start

1. Check the meter and sampling requirements in [Hardware and setup](docs/hardware-and-setup.md).
2. Feed its MQTT power measurements into a Home Assistant power sensor.
3. Add **De'Longhi Dedica** under **Settings → Devices & services → Add integration** and select that sensor.
4. Add the dashboard card:

```yaml
type: custom:delonghi-dedica-card
```

## Documentation

| Topic | Description |
|-------|-------------|
| [Hardware and setup](docs/hardware-and-setup.md) | Tested devices, coherent metering and MQTT sensor setup |
| [Cycle detection](docs/cycle-detection.md) | Pump detection and classification limits |
| [Water and descaling](docs/water-and-descaling.md) | Tank estimates, recording and warning forecasts |
| [Grinder and cards](docs/grinder-and-cards.md) | Bean estimates, controls and dashboard variants |
| [Power traces](docs/power-traces/README.md) | Recorded power-cycle analysis |

## Nix

The flake packages the integration for NixOS. Add it to
`services.home-assistant.customComponents`:

```nix
{
  inputs.delonghi-dedica.url = "github:pschmitt/homeassistant-delonghi-dedica";

  # in a NixOS module
  services.home-assistant.customComponents = [
    inputs.delonghi-dedica.packages.${pkgs.stdenv.hostPlatform.system}.delonghi_dedica
  ];
}
```

Or apply `inputs.delonghi-dedica.overlays.default` and use
`pkgs.home-assistant-custom-components.delonghi_dedica`.

## License

The project metadata declares GPL-3.0-or-later for code, but the current
[LICENSE](LICENSE) file contains GPL-2.0 text; these need to be reconciled.
Brand and logo images are not covered by the code license. De'Longhi and
Dedica are trademarks of De'Longhi S.p.A.
