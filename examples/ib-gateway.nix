# Import on a host that already uses this repository's overlay.
{ lib, pkgs, ... }:
{
  nixpkgs.config.allowUnfreePredicate = pkg: lib.getName pkg == "ib-gateway";

  system.services.ib-gateway = {
    process.argv = [ (lib.getExe pkgs.ib-gateway-launcher) ];
    systemd.service.serviceConfig = {
      DynamicUser = true;
      StateDirectory = "ib-gateway";
      RuntimeDirectory = "ib-gateway";
      StateDirectoryMode = "0700";
      RuntimeDirectoryMode = "0700";
      LoadCredential = "gateway.toml:/etc/ib-gateway/gateway.toml";
      KillMode = "mixed";
      Restart = "no";
      LimitCORE = 0;
    };
  };
}
