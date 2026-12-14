{
  lib,
  buildHomeAssistantComponent,
}:
let
  manifest = lib.importJSON ../custom_components/delonghi_dedica/manifest.json;
in
buildHomeAssistantComponent {
  owner = "pschmitt";
  domain = "delonghi_dedica";
  inherit (manifest) version;

  src = lib.fileset.toSource {
    root = ../.;
    fileset = ../custom_components;
  };

  meta = {
    description = "Home Assistant custom component: De'Longhi Dedica";
    homepage = "https://github.com/pschmitt/homeassistant-delonghi-dedica";
    changelog = "https://github.com/pschmitt/homeassistant-delonghi-dedica/releases";
    license = lib.licenses.gpl2Only;
    platforms = lib.platforms.linux;
  };
}
