final: prev: {
  ib-gateway = final.callPackage ./pkgs/ib-gateway.nix { };
  ibc = final.callPackage ./pkgs/ibc.nix { };
  ib-gateway-launcher = final.callPackage ./pkgs/ib-gateway-launcher.nix { };
}
