{
  lib,
  replaceVarsWith,
  python3,
  writeText,
  dejavu_fonts,
  fontconfig,
  gtk3,
  xorg-server,
  ib-gateway,
  ibc,
}:

replaceVarsWith {
  name = "ib-gateway-launcher";
  src = ./ib-gateway-launcher.py;
  dir = "bin";
  isExecutable = true;
  replacements = {
    python = lib.getExe python3;
    xvfb = lib.getExe' xorg-server "Xvfb";
    gateway = ib-gateway;
    inherit ibc;
    dlopen = lib.makeLibraryPath [ fontconfig gtk3 ];
    fonts = dejavu_fonts;
    fontConfig = writeText "fonts.conf" ''
      <fontconfig>
        <dir prefix="xdg">fonts</dir>
        <cachedir prefix="xdg">fontconfig</cachedir>
      </fontconfig>
    '';
  };
  meta = {
    description = "Run IB Gateway and IBC on a private virtual display";
    mainProgram = "ib-gateway-launcher";
    platforms = [ "x86_64-linux" ];
  };
}
