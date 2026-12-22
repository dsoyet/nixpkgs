{
  description = "Personal Nix package collection";

  outputs = { self }: {
    overlays.default = import ./overlay.nix;
  };
}
