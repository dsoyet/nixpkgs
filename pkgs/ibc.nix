{
  lib,
  stdenvNoCC,
  fetchurl,
  jdk17_headless,
  unzip,
}:

let
  handler = fetchurl {
    url = "https://raw.githubusercontent.com/IbcAlpha/IBC/2be2ecd05d7707f97479fda9ad098fdcc15ab807/src/ibcalpha/ibc/SecondFactorAuthenticationDialogHandler.java";
    hash = "sha256-0VBNFOkdAigzrecnVlEvkqRS9CfkyouxhIXDebf3QI4=";
  };
in
stdenvNoCC.mkDerivation (finalAttrs: {
  pname = "ibc";
  version = "3.24.2";

  src = fetchurl {
    url = "https://github.com/IbcAlpha/IBC/releases/download/${finalAttrs.version}/IBCLinux-${finalAttrs.version}.zip";
    hash = "sha256-zAl8od+nVBOl++AuR0MFCvFfMwjrapfHabPP+YUMgMU=";
  };

  nativeBuildInputs = [ jdk17_headless unzip ];
  sourceRoot = ".";

  # dsoyet/nix@0d89cac36fe0f89253feea2fecbf6c56c46945a6, modules/services/ib-gateway-totp
  buildPhase = ''
    runHook preBuild
    cp ${handler} SecondFactorAuthenticationDialogHandler.java
    chmod u+w SecondFactorAuthenticationDialogHandler.java
    substituteInPlace SecondFactorAuthenticationDialogHandler.java \
      --replace-fail 'setLoginState(LoginManager.LoginState.TWO_FA_IN_PROGRESS);' \
        $'setLoginState(LoginManager.LoginState.TWO_FA_IN_PROGRESS);\n                TotpLogin.handle(window);'
    javac --release 11 -cp IBC.jar -d classes SecondFactorAuthenticationDialogHandler.java ${./ibc}/TotpLogin.java
    jar --update --file IBC.jar --date=2000-01-01T00:00:00Z -C classes .
    runHook postBuild
  '';

  doCheck = true;
  checkPhase = ''
    runHook preCheck
    javac --release 11 -cp IBC.jar -d tests ${./ibc}/TotpLoginTest.java
    java -cp IBC.jar:tests ibcalpha.ibc.TotpLoginTest
    runHook postCheck
  '';

  installPhase = ''
    runHook preInstall
    install -Dm644 IBC.jar "$out/share/java/IBC.jar"
    install -Dm644 LICENSE.txt "$out/share/doc/ibc/LICENSE.txt"
    runHook postInstall
  '';

  meta = {
    description = "Interactive Brokers Controller with Mobile Authenticator support";
    homepage = "https://github.com/IbcAlpha/IBC";
    license = lib.licenses.gpl3Plus;
    sourceProvenance = [ lib.sourceTypes.binaryBytecode ];
    platforms = lib.platforms.linux;
  };
})
