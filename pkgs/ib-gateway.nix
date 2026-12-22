{
  lib,
  stdenv,
  fetchurl,
  autoPatchelfHook,
  alsa-lib,
  at-spi2-core,
  cairo,
  fontconfig,
  freetype,
  gdk-pixbuf,
  glib,
  gtk3,
  pango,
  libx11,
  libxext,
  libxi,
  libxrender,
  libxtst,
  zlib,
}:

stdenv.mkDerivation (finalAttrs: {
  pname = "ib-gateway";
  version = "10.50.1j";

  # IBKR's stable URL rotates. Use the archived standalone installer.
  src = fetchurl {
    url = "https://github.com/gnzsnz/ib-gateway-docker/releases/download/ibgateway-stable%40${finalAttrs.version}/ibgateway-${finalAttrs.version}-standalone-linux-x64.sh";
    hash = "sha256-pMzPFz++DMfALTxikUaU1h55hW9o7Crb4x56eiOqFz4=";
  };

  nativeBuildInputs = [ autoPatchelfHook ];
  buildInputs = [
    stdenv.cc.cc.lib
    alsa-lib
    at-spi2-core
    cairo
    fontconfig
    freetype
    gdk-pixbuf
    glib
    gtk3
    pango
    libx11
    libxext
    libxi
    libxrender
    libxtst
    zlib
  ];

  dontUnpack = true;
  dontAutoPatchelf = true;
  dontPatchELF = true;
  dontStrip = true;

  installPhase = ''
    runHook preInstall
    export HOME="$PWD/home" INSTALL4J_TEMP="$PWD/extract"
    mkdir -p "$HOME" "$INSTALL4J_TEMP" "$out/jre"
    bash "$src" __i4j_extract_and_exit
    tar xzf extract/*.dir/jre.tar.gz -C "$out/jre"
    # No video playback or GPU pipeline on Xvfb. Keep Prism software rendering.
    rm "$out"/jre/lib/{libavplugin-*.so,libprism_es2.so}

    # install4j itself needs the bundled JVM before the normal fixup phase.
    autoPatchelf "$out/jre"
    export INSTALL4J_JAVA_HOME_OVERRIDE="$out/jre" INSTALL4J_DISABLE_BUNDLED_JRE=true
    bash "$src" -q -dir "$PWD/gateway"
    cd gateway
    mv jars "$out/"
    cp .install4j/i4jruntime.jar "$out/"
    sed -n 's/.*<variable name="javaOptions" value="\([^"]*\)".*/\1/p' .install4j/i4jparams.conf > "$out/java.args"
    test -s "$out/java.args"
    grep '^-[^D]' ibgateway.vmoptions >> "$out/java.args"
    runHook postInstall
  '';

  meta = {
    description = "Interactive Brokers API Gateway with its bundled Java runtime";
    homepage = "https://www.interactivebrokers.com/en/trading/ibgateway-stable.php";
    license = lib.licenses.unfree;
    sourceProvenance = [ lib.sourceTypes.binaryNativeCode ];
    platforms = [ "x86_64-linux" ];
  };
})
