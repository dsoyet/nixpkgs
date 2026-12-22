# IB Gateway on x86_64 Linux

Use [ib-gateway.nix](ib-gateway.nix) with this repository's overlay. If the host already has an unfree allowlist, add `ib-gateway` to that predicate. The example does not import itself into any host.

Create `/etc/ib-gateway/gateway.toml` outside the checkout, owned by root with mode 0600. Use the Mobile Authenticator URI issued for the account. Do not use a Nix path literal, `builtins.readFile`, or `environment.etc.*.text` for this file.

```toml
username = "REPLACE_ME"
password = 'REPLACE_ME'
totp_uri = "otpauth://totp/REPLACE_ME?secret=REPLACE_ME"
mode = "paper"
read_only = true
existing_session = "secondary"
restart_utc = "05:00"
```

Only the first three entries are required. The remaining entries show the defaults. Use `live` for Live. Use a dedicated state directory per account and mode. IBC reads Latin-1 credentials and trims whitespace. Literal TOML strings preserve backslashes. The session choices are `secondary` (yield to the other session), `primary` and `primaryoverride` (can displace another session).

The example loads the TOML through systemd credentials. For foreground use, set `STATE_DIRECTORY` and `RUNTIME_DIRECTORY` to private, writable directories and pass the TOML path as the sole argument. Use a volatile runtime directory. Gateway writes its preferences and launcher log under the state directory. The launcher creates a 0700 temporary directory for Xauthority, the IBC settings and the TOTP URI. It removes that directory on exit. Use SIGTERM to stop the launcher.

The launcher stops on an explicit login failure. A login timeout (IBC timeout or five minutes without completion) permits one more JVM launch after 60 seconds. Gateway may retry network connections within that window. Keep systemd restart disabled to avoid resetting the retry budget. Daily restart uses Gateway's own restart marker. Keep the host clock synchronized.

## API access

Live uses TCP 4001 and Paper uses TCP 4002. Keep the host firewall enabled and both ports closed to non-loopback traffic. Check for trusted interfaces and broader port ranges. IBC rejects incoming connection prompts. Trusted IPs do not guarantee a loopback bind. Verify the listening addresses after login with `ss -lntp '( sport = :4001 or sport = :4002 )'`. Check the effective read-only setting before attaching clients, especially when reusing existing state.

On hosts already using nftables, this additional NixOS rule blocks non-loopback access for IPv4 and IPv6 even if another chain accepts these ports.

```nix
networking.nftables.tables.ib-gateway = {
  family = "inet";
  content = ''
    chain input {
      type filter hook input priority -10; policy accept;
      iifname != "lo" tcp dport { 4001, 4002 } drop
    }
  '';
};
```

## Build

From the project root in the Linux VM, use the Nixpkgs revision previously validated in bestnix. This repository does not pin a second Nixpkgs input.

```sh
nix build --impure --no-link --print-out-paths --expr '
  let
    nixpkgs = builtins.getFlake "git+https://github.com/NixOS/nixpkgs?rev=78fb3452a814698039a509beb013a682a82c3a01&shallow=1";
    pkgs = import nixpkgs.outPath {
      system = "x86_64-linux";
      overlays = [ (import ./overlay.nix) ];
      config.allowUnfreePredicate = pkg: pkg.pname == "ib-gateway";
    };
  in [ pkgs.ib-gateway pkgs.ibc pkgs.ib-gateway-launcher ]'
```

Building IBC runs the original TOTP tests. For offline GUI tests, block IPv4 and IPv6 socket creation for the launcher and all children before starting with dummy data. A network namespace alone may still allow outbound connections through smolvm. Xvfb only needs local Unix sockets.
