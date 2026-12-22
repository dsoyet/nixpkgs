# Personal Nix packages

Independent packaging for third-party software. Host configurations remain in [bestnix](https://github.com/dsoyet/bestnix).

## Packages

- `ib-gateway`: IB Gateway 10.50.1j with its bundled Java runtime.
- `ibc`: IBC 3.24.2 with the existing TOTP extension.
- `ib-gateway-launcher`: native launcher with Xvfb and IBC.

See [IB Gateway](examples/ib-gateway.md) for building, configuration and the service example.

## Use from a NixOS flake

Add this input to your own flake:

```nix
inputs.personalPkgs.url = "github:dsoyet/nixpkgs";
```

Pass the input to your outputs and add `personalPkgs.overlays.default` to the host's `nixpkgs.overlays`. The overlay uses the consumer's Nixpkgs revision instead of maintaining a separate lock.

The package names are unchanged from bestnix. IB Gateway requires an explicit unfree license exception.

The original TOTP Java files retain their GPL-3.0-or-later license notices. The upstream applications retain their respective licenses.
