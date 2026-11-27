# ansible-role-xrdp

[Version française](README.md)

Ansible role that installs and configures a **multi-session xrdp** server on
openSUSE Leap 15.6: Xorg backend (`xorgxrdp`), **XFCE** desktop, **TLS-only**
transport and, optionally, **audio redirection** to the RDP client through
PipeWire.

Each connected user gets their own Xorg server. The role only covers the RDP
host itself: accounts, directory services and home directory storage are out
of scope.

## What the role does

- Installs `xrdp`, `xorgxrdp` and an XFCE desktop (configurable list).
- `xrdp.ini` (edited key by key, section-aware):
  - `security_layer=tls`, `ssl_protocols=TLSv1.2, TLSv1.3`: legacy RDP
    security (native RC4 encryption) is never negotiated;
  - listening port, certificate and key;
  - removes the `Xvnc`, `vnc-any` and `neutrinordp-any` backends so that only
    Xorg is offered;
  - enables the `rdpsnd` sound channel only when audio is requested.
- `sesman.ini` (edited key by key, the rest of the packaged file is kept):
  - `AllowRootLogin=false` (the Leap 15.6 package ships `true`);
  - session cap, reconnection policy, time limits;
  - access restricted to a Unix group when `xrdp_allowed_group` is set (the
    group is created, `AlwaysGroupCheck=true`).
- TLS certificate: copies a provided certificate, otherwise generates a
  self-signed RSA certificate with a SAN (DNS and IP). An existing certificate
  without a SAN is replaced; one with a SAN is kept. Private key mode `0600`.
- `startwm.sh`: starts XFCE, forces software OpenGL rendering (GPU-less
  machines) and terminates the logind session when the desktop exits (see
  below).
- Removes `xfce4-power-manager` and its plugin from the XFCE panel template.
- Audio (optional): replaces PulseAudio with PipeWire, installs
  `pipewire-module-xrdp` (Leap 15.6 Backports repository), pins the graph
  rate to the `rdpsnd` rate (44,100 Hz) and stabilises the quantum.
- Firewall (optional): opens the port in firewalld, for the whole zone or only
  for given source networks.
- Enables and starts `xrdp-sesman` and `xrdp`.

A second run reports no change (checked by Molecule).

### Session end and the `closing` state

Without care, some sessions stay in the `closing` state in `loginctl`
forever: a process started by the session (for instance the `pw-cli` client
launched by the `pipewire-module-xrdp` autostart, which must stay connected
for sound to work) outlives the desktop, and logind waits for the session to
empty. `startwm.sh` therefore does not use `exec`: when the desktop exits, it
calls `loginctl kill-session` on **its own** session (not
`terminate-session`, which has no effect on a session already in `closing`).
Other sessions of the same user are left alone. Disable with
`xrdp_reap_session_on_logout: false`.

## Requirements

- openSUSE Leap 15.6, systemd.
- Python 3.11 on the target (`python311`): the default Python 3.6 is no longer
  accepted by recent ansible-core releases. The example playbook installs it
  before gathering facts.
- ansible-core 2.22 (the only version tested; `min_ansible_version` reflects it).
- Collections: `community.general`, `ansible.posix` (see `requirements.yml`).
- Leap 15.6 Backports repository enabled (the default) for XFCE and
  `pipewire-module-xrdp`.

## Variables

All defaults live in [`defaults/main.yml`](defaults/main.yml).

| Variable | Default | Purpose |
| --- | --- | --- |
| `xrdp_port` | `3389` | RDP listener TCP port. |
| `xrdp_tls_protocols` | `TLSv1.2, TLSv1.3` | Accepted TLS versions (TLS 1.0/1.1 and SSL rejected by validation). |
| `xrdp_tls_ciphers` | `""` | OpenSSL cipher string; empty = OpenSSL default. |
| `xrdp_tls_cert_src` / `xrdp_tls_key_src` | `""` | Certificate and key to copy from the controller (both or neither). |
| `xrdp_tls_cert_path` / `xrdp_tls_key_path` | `/etc/xrdp/cert.pem` / `key.pem` | Paths on the target. |
| `xrdp_tls_common_name` | host FQDN | CN of the self-signed certificate. |
| `xrdp_tls_san_dns` / `xrdp_tls_san_ip` | CN / default IPv4 | SAN of the self-signed certificate. |
| `xrdp_tls_key_size` / `xrdp_tls_days` | `3072` / `825` | RSA key size, validity period. |
| `xrdp_crypt_level` | `high` | `crypt_level` key in xrdp.ini. |
| `xrdp_disabled_backends` | `[Xvnc, vnc-any, neutrinordp-any]` | Sections removed from xrdp.ini. |
| `xrdp_max_sessions` | `10` | Concurrent sessions (size it on available memory). |
| `xrdp_kill_disconnected` | `true` | `true`: a disconnect closes the session. |
| `xrdp_reconnect_validated` | `false` | Must be `true` to set `xrdp_kill_disconnected` to `false`. |
| `xrdp_disconnected_timelimit` | `300` | Seconds before a disconnected session is closed (1 to 900 required in reconnect mode). |
| `xrdp_idle_timelimit` | `0` | Disconnect after inactivity (0 = never). |
| `xrdp_session_policy` | `Default` | sesman session identity policy. |
| `xrdp_max_login_retry` | `4` | Login attempts. |
| `xrdp_allowed_group` | `""` | Only Unix group allowed to log in; empty = no group restriction. |
| `xrdp_desktop_packages` | xrdp, xorgxrdp, XFCE… | Desktop packages. |
| `xrdp_extra_packages` | `[]` | Extra applications. |
| `xrdp_session_command` | `startxfce4` | Desktop command. |
| `xrdp_software_rendering` | `true` | Software OpenGL rendering (llvmpipe). |
| `xrdp_reap_session_on_logout` | `true` | `loginctl kill-session` when the desktop exits. |
| `xrdp_remove_power_manager` | `true` | Removes `xfce4-power-manager` and its panel plugin. |
| `xrdp_audio_enabled` | `false` | PipeWire audio redirection (replaces PulseAudio). |
| `xrdp_audio_conflicting_packages` | `[pulseaudio]` | Packages removed before PipeWire. |
| `xrdp_audio_packages` | pipewire, pipewire-pulseaudio, wireplumber, pipewire-module-xrdp | Audio stack. |
| `xrdp_audio_clock_rate` / `xrdp_audio_quantum` | `44100` / `2048` | PipeWire graph rate and quantum. |
| `xrdp_firewall_open` | `false` | The firewall is only touched when `true`. |
| `xrdp_firewall_zone` | `public` | firewalld zone. |
| `xrdp_firewall_sources` | `[]` | Allowed networks; empty = whole zone. |
| `xrdp_service_enabled` / `xrdp_service_state` | `true` / `started` | Service state. |

RDP login as root is not configurable: it is always denied.

## Example

```yaml
- name: xrdp remote desktop hosts
  hosts: xrdp_hosts
  roles:
    - role: xrdp
      vars:
        xrdp_allowed_group: rdpusers
        xrdp_audio_enabled: true
        xrdp_firewall_open: true
        xrdp_firewall_sources:
          - 192.0.2.0/24
```

A complete playbook and inventory are in [`examples/`](examples/)
(`examples/roles/xrdp` is a symlink to the repository root):

```sh
ansible-galaxy collection install -r requirements.yml
cd examples
ansible-playbook -i inventory.yml site.yml
```

On the client side, local audio output must be enabled (Remmina: "Audio
output mode" = Local; FreeRDP: `/sound`; Windows client: enabled by default).

## Tested platforms

| Platform | Test |
| --- | --- |
| openSUSE Leap 15.6 (image `registry.opensuse.org/opensuse/leap:15.6`) | Molecule, podman container running systemd |

No other platform is claimed. openSUSE Leap 16.0 is not supported: its
repositories provide neither `xorgxrdp` nor `pipewire-module-xrdp` (checked on
2026-11-27).

## Tests

Tools in a local virtual environment:

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
export PATH="$PWD/.venv/bin:$PATH" ANSIBLE_COLLECTIONS_PATH="$PWD/.ansible/collections"
ansible-galaxy collection install -r requirements.yml containers.podman -p "$ANSIBLE_COLLECTIONS_PATH"

yamllint -s .
ansible-lint
(cd examples && ansible-playbook -i inventory.yml site.yml --syntax-check)
molecule test        # requires podman
```

The Molecule scenario (`molecule/default`) builds a Leap 15.6 image with
systemd, applies the role with audio and group restriction enabled, runs it a
second time to check that no task changes, then verifies:

- `xrdp` and `xrdp-sesman` running and enabled, port 3389 listening;
- the keys set in `xrdp.ini` and `sesman.ini`, and that unmanaged sections
  are preserved;
- private key permissions;
- with an RDP negotiation probe (`molecule/default/files/rdp_neg_probe.py`),
  that a legacy RDP security request is refused and that a TLS request leads
  to a TLS 1.2 or 1.3 handshake;
- presence of the audio module and PipeWire configuration.

The [`.github/workflows/ci.yml`](.github/workflows/ci.yml) workflow runs
yamllint, ansible-lint, the syntax check and Molecule.

## Limitations

- The test container has neither a real graphical session nor a full RDP
  client: opening an XFCE desktop and end-to-end sound are not tested
  automatically.
- The firewalld part is not exercised by Molecule (firewalld does not run in
  the rootless container); only its syntax is checked.
- The self-signed certificate encrypts traffic without authenticating the
  server; provide a certificate issued by a trusted authority in production.
- `xrdp_tls_ciphers` and the protocol list are passed to xrdp as is; their
  effect depends on the target's OpenSSL version.
- Dynamic desktop resizing is not configured: the `enable_dynamic_resizing`
  option does not exist in xrdp 0.9.13, the Leap 15.6 version (checked in the
  package binaries' strings).

### Removed compared to the original use

This role was extracted from a larger deployment where it relied on other
roles. The following were removed so that it works on its own:

- directory-based authentication (PAM/SSSD, Kerberos): here, any account that
  PAM accepts locally may log in, subject to `xrdp_allowed_group`;
- network home directories and shares (NFS) and the desktop shortcuts that
  pointed to them;
- application launchers placed on the desktop and XFCE look-and-feel tweaks;
- the full rewrite of `sesman.ini`: the role now only changes the keys it
  manages and keeps the rest of the packaged file.

## License

No license has been chosen for this repository yet.
