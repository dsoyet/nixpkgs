#!@python@ -I
import fcntl
import os
import re
import secrets
import select
import signal
import subprocess
import sys
import tempfile
import threading
import time
import tomllib
from contextlib import contextmanager
from pathlib import Path

stopping = threading.Event()


def configure(path, run):
    with path.open("rb") as file:
        cfg = tomllib.load(file)
    mode = cfg.pop("mode", "paper")
    readonly = cfg.pop("read_only", True)
    action = cfg.pop("existing_session", "secondary")
    restart = cfg.pop("restart_utc", "05:00")
    user, password, uri = (cfg.pop(key) for key in ("username", "password", "totp_uri"))
    if (
        cfg
        or mode not in ("live", "paper")
        or type(readonly) is not bool
        or action not in ("secondary", "primary", "primaryoverride")
        or not re.fullmatch(r"([01][0-9]|2[0-3]):[0-5][0-9]", restart)
        or not uri.startswith("otpauth://totp/")
        or not re.search(r"[?&]secret=[^&]+", uri)
        or any(not s or not s.isprintable() or s.strip() != s for s in (user, password, uri))
    ):
        raise ValueError

    # IBC reads ISO-8859-1 Java Properties and trims its values.
    hour, minute = map(int, restart.split(":"))
    settings = {
        "IbLoginId": user,
        "IbPassword": password,
        "SecondFactorDevice": "Mobile Authenticator",
        "TradingMode": mode,
        "ReadOnlyApi": "yes" if readonly else "no",
        "OverrideTwsApiPort": 4001 if mode == "live" else 4002,
        "AcceptIncomingConnectionAction": "reject",
        "ExistingSessionDetectedAction": action,
        "AutoRestartTime": f"{hour % 12 or 12:02}:{minute:02} {'AM' if hour < 12 else 'PM'}",
        "ReloginAfterSecondFactorAuthenticationTimeout": "no",
        "LogStructureWhen": "never",
    }
    with (run / "config.ini").open("x", encoding="latin1") as file:
        for key, value in settings.items():
            print(key, "=", str(value).replace("\\", "\\\\"), sep="", file=file)
    (run / "totp").write_text(uri)
    return mode


@contextmanager
def child(args, **kwargs):
    proc = subprocess.Popen(args, stderr=subprocess.DEVNULL, **kwargs)
    try:
        yield proc
    finally:
        proc.terminate()
        try:
            proc.wait(15)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()


def monitor(java, display):
    # Never forward arbitrary vendor output, even on failure.
    logged_in = threading.Event()
    failed = threading.Event()

    def read_output():
        for line in java.stdout:
            if b" IBC: Login dialog WINDOW_OPENED" in line:
                print("IBC detected the login dialog", flush=True)
            elif b" IBC: Login has completed" in line:
                logged_in.set()
                print("Login completed", flush=True)
            elif any(
                msg in line
                for msg in (
                    b" IBC: Login failed",
                    b" IBC: Login error message:",
                    b" IBC: Too many failed login attempts",
                    b"Mobile Authenticator submission failed",
                    b" IBC: End this session and let the other session proceed",
                    b"so end this session and let the other one proceed",
                )
            ):
                failed.set()

    reader = threading.Thread(target=read_output, daemon=True)
    reader.start()
    deadline = time.monotonic() + 300
    while not stopping.wait(0.5):
        if display.poll() is not None:
            sys.exit("Virtual display stopped unexpectedly")
        if java.poll() is not None:
            reader.join()
        if failed.is_set():
            sys.exit("Login failed")
        if java.returncode is not None:
            return java.returncode
        if not logged_in.is_set() and time.monotonic() >= deadline:
            return 88
    return 0


def launch(state, run, mode, display):
    args = [
        "@gateway@/jre/bin/java",
        "@@gateway@/java.args",
        "-Dprism.order=sw",
        "-Duser.timezone=UTC",
        f"-Duser.home={state}",
        f"-Djava.io.tmpdir={run}",
        f"-DjtsConfigDir={state}",
        "-Dexe4j.isInstall4j=true",
        "-Dinstall4jType=standalone",
        "-Dchannel=stable",
        "-DinstallDir=@gateway@",
        "-Dtwslaunch.autoupdate.serviceImpl=com.ib.tws.twslaunch.install4j.Install4jAutoUpdateService",
        "-Dibcsessionid=" + secrets.token_hex(8),
        "-cp",
        "@gateway@/jars/*:@gateway@/i4jruntime.jar:@ibc@/share/java/IBC.jar",
    ]
    retried = False
    last_restart = 0
    while not stopping.is_set():
        markers = list(state.glob("*/autorestart"))
        if len(markers) > 1:
            sys.exit("Multiple Gateway restart files")
        restart = [f"-Drestart={markers[0].parent.name}"] if markers else []
        command = args + restart + ["ibcalpha.ibc.IbcGateway", run / "config.ini"]
        print(f"Starting IB Gateway ({mode})", flush=True)
        # AWT and JavaFX dlopen fontconfig and GTK by soname.
        env = dict(os.environ, LD_LIBRARY_PATH="@dlopen@")
        with child(command, stdout=subprocess.PIPE, env=env) as java:
            code = monitor(java, display)
        if stopping.is_set():
            return
        if code in (87, 88) and not retried:  # IBC 1111/1112 modulo 256
            retried = True
            print("Login timed out, retrying once in 60 seconds", flush=True)
            stopping.wait(60)
        elif code not in (87, 88) and any(state.glob("*/autorestart")):
            now = time.monotonic()
            if last_restart and now - last_restart < 3600:
                sys.exit("Repeated Gateway restart request")
            last_restart = now
            stopping.wait(5)
        elif code == 0:
            return
        else:
            sys.exit(f"Gateway stopped (status {code})")


def main():
    if len(sys.argv) > 2:
        sys.exit("Usage: ib-gateway-launcher [gateway.toml]")
    os.umask(0o077)
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: stopping.set())
    state = Path(os.environ["STATE_DIRECTORY"]).resolve()
    runtime = Path(os.environ["RUNTIME_DIRECTORY"]).resolve()
    config = (
        Path(sys.argv[1])
        if len(sys.argv) == 2
        else Path(os.environ["CREDENTIALS_DIRECTORY"]) / "gateway.toml"
    )
    with (
        (state / "gateway.lock").open("a") as lock,
        tempfile.TemporaryDirectory(dir=runtime) as tmp,
    ):
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        run = Path(tmp)
        mode = configure(config, run)
        os.chdir(state)
        if not Path("jts.ini").exists():
            Path("jts.ini").write_text(
                "[IBGateway]\nWriteDebug=false\nTrustedIPs=127.0.0.1\nApiOnly=true\n"
                "[Logon]\nLocale=en\nTimeZone=Etc/UTC\ndisplayedproxymsg=1\nUseSSL=true\n"
            )
        # Xauthority FamilyWild, empty address and display number for -displayfd.
        auth = run / "Xauthority"
        auth.write_bytes(
            b"\xff\xff\0\0\0\0\0\x12MIT-MAGIC-COOKIE-1\0\x10" + secrets.token_bytes(16)
        )
        # Fontconfig tries to unlink .uuid in every directory it scans.
        fonts = run / "fonts"
        fonts.mkdir()
        for font in Path("@fonts@/share/fonts/truetype").glob("*.ttf"):
            (fonts / font.name).symlink_to(font)
        os.environ.update(
            HOME=str(state),
            TZ="UTC",
            XAUTHORITY=str(auth),
            XDG_DATA_HOME=str(run),
            XDG_CACHE_HOME=str(run),
            FONTCONFIG_FILE="@fontConfig@",
            IB_GATEWAY_TOTP_FILE=str(run / "totp"),
        )
        args = [
            "@xvfb@",
            "-displayfd",
            "1",
            "-auth",
            auth,
            "-nolisten",
            "tcp",
            "-screen",
            "0",
            "1024x768x24",
        ]
        with child(args, stdout=subprocess.PIPE) as display:
            if not select.select([display.stdout], [], [], 10)[0]:
                sys.exit("Virtual display timed out")
            number = int(display.stdout.readline())
            os.environ["DISPLAY"] = f":{number}"
            launch(state, run, mode, display)


if __name__ == "__main__":
    try:
        main()
    except BlockingIOError:
        sys.exit("Gateway state directory already in use")
    except (KeyError, ValueError, TypeError, AttributeError, OSError):
        sys.exit("Invalid Gateway configuration or runtime environment")
