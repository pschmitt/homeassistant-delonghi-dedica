{
  description = "Home Assistant custom component: De'Longhi Dedica";

  inputs.nixpkgs.url = "github:nixos/nixpkgs/nixos-unstable";

  outputs =
    { self, nixpkgs }:
    let
      forAllSystems = nixpkgs.lib.genAttrs [
        "x86_64-linux"
        "aarch64-linux"
      ];
    in
    {
      # pkgs.home-assistant-custom-components.delonghi_dedica
      overlays.default = final: prev: {
        home-assistant-custom-components = prev.home-assistant-custom-components // {
          delonghi_dedica = final.callPackage ./nix/package.nix { };
        };
      };

      packages = forAllSystems (
        system:
        let
          pkgs = nixpkgs.legacyPackages.${system};
        in
        {
          delonghi_dedica = pkgs.callPackage ./nix/package.nix { };
          default = self.packages.${system}.delonghi_dedica;
        }
      );

      formatter = forAllSystems (system: nixpkgs.legacyPackages.${system}.nixfmt);
    };
}
