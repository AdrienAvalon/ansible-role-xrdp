# ansible-role-xrdp

[English version](README.en.md)

Rôle Ansible qui installe et configure un serveur **xrdp multi-session** sur
openSUSE Leap 15.6 : backend Xorg (`xorgxrdp`), bureau **XFCE**, transport
**TLS seul** et, en option, **redirection audio** vers le client RDP via
PipeWire.

Chaque utilisateur connecté obtient son propre serveur Xorg. Le rôle ne fait
que la partie « poste RDP » : comptes, annuaire et stockage des dossiers
personnels sont hors de son périmètre.

## Ce que fait le rôle

- Installe `xrdp`, `xorgxrdp` et un bureau XFCE (liste réglable).
- `xrdp.ini` (modifié clé par clé, section par section) :
  - `security_layer=tls`, `ssl_protocols=TLSv1.2, TLSv1.3` : la sécurité RDP
    historique (chiffrement RC4 natif) n'est jamais négociée ;
  - port d'écoute, certificat et clé ;
  - retire les backends `Xvnc`, `vnc-any` et `neutrinordp-any` pour ne laisser
    que Xorg ;
  - active le canal son `rdpsnd` seulement si l'audio est demandé.
- `sesman.ini` (modifié clé par clé, le reste du fichier du paquet est gardé) :
  - `AllowRootLogin=false` (le paquet de Leap 15.6 livre `true`) ;
  - plafond de sessions, politique de reconnexion, délais ;
  - accès restreint à un groupe Unix si `xrdp_allowed_group` est renseigné
    (le groupe est créé, `AlwaysGroupCheck=true`).
- Certificat TLS : copie d'un certificat fourni, sinon génération d'un
  certificat auto-signé RSA avec SAN (DNS et IP). Un certificat existant sans
  SAN est remplacé ; un certificat avec SAN est conservé. Clé en `0600`.
- `startwm.sh` : lance XFCE, force le rendu OpenGL logiciel (machines sans GPU)
  et termine la session logind à la sortie du bureau (voir plus bas).
- Retire `xfce4-power-manager` et son greffon du gabarit de panneau XFCE.
- Audio (facultatif) : remplace PulseAudio par PipeWire, installe
  `pipewire-module-xrdp` (dépôt Backports de Leap 15.6), fixe la fréquence du
  graphe sur celle de `rdpsnd` (44 100 Hz) et stabilise le quantum.
- Pare-feu (facultatif) : ouvre le port dans firewalld, pour toute la zone ou
  seulement pour des réseaux sources donnés.
- Active et démarre `xrdp-sesman` et `xrdp`.

Un second passage ne produit aucun changement (vérifié par Molecule).

### Fin de session et état `closing`

Sans précaution, certaines sessions restent indéfiniment en état `closing`
dans `loginctl` : un processus lancé par la session (par exemple le client
`pw-cli` démarré par l'autostart de `pipewire-module-xrdp`, qui doit rester
connecté pour que le son fonctionne) survit au bureau, et logind attend que
la session se vide. `startwm.sh` n'utilise donc pas `exec` : quand le bureau
se termine, il appelle `loginctl kill-session` sur **sa** session (et non
`terminate-session`, sans effet sur une session déjà en `closing`). Les
autres sessions du même utilisateur ne sont pas touchées. Désactivable avec
`xrdp_reap_session_on_logout: false`.

## Prérequis

- openSUSE Leap 15.6, systemd.
- Python 3.11 sur la cible (`python311`) : le Python 3.6 fourni par défaut
  n'est plus accepté par les versions récentes d'ansible-core. Le playbook
  d'exemple l'installe avant la collecte des faits.
- ansible-core 2.22 (seule version testée ; `min_ansible_version` en découle).
- Collections : `community.general`, `ansible.posix` (voir `requirements.yml`).
- Dépôt Backports de Leap 15.6 activé (c'est le cas par défaut) pour XFCE et
  `pipewire-module-xrdp`.

## Variables

Toutes les valeurs par défaut sont dans [`defaults/main.yml`](defaults/main.yml).

| Variable | Défaut | Rôle |
| --- | --- | --- |
| `xrdp_port` | `3389` | Port TCP du listener RDP. |
| `xrdp_tls_protocols` | `TLSv1.2, TLSv1.3` | Versions TLS acceptées (TLS 1.0/1.1 et SSL refusés par validation). |
| `xrdp_tls_ciphers` | `""` | Suites OpenSSL ; vide = choix d'OpenSSL. |
| `xrdp_tls_cert_src` / `xrdp_tls_key_src` | `""` | Certificat et clé à copier depuis le contrôleur (les deux ou aucun). |
| `xrdp_tls_cert_path` / `xrdp_tls_key_path` | `/etc/xrdp/cert.pem` / `key.pem` | Emplacements sur la cible. |
| `xrdp_tls_common_name` | FQDN de l'hôte | CN du certificat auto-signé. |
| `xrdp_tls_san_dns` / `xrdp_tls_san_ip` | CN / IPv4 par défaut | SAN du certificat auto-signé. |
| `xrdp_tls_key_size` / `xrdp_tls_days` | `3072` / `825` | Taille de clé RSA, durée de validité. |
| `xrdp_crypt_level` | `high` | Clé `crypt_level` de xrdp.ini. |
| `xrdp_disabled_backends` | `[Xvnc, vnc-any, neutrinordp-any]` | Sections retirées de xrdp.ini. |
| `xrdp_max_sessions` | `10` | Sessions simultanées (à dimensionner sur la mémoire). |
| `xrdp_kill_disconnected` | `true` | `true` : une déconnexion ferme la session. |
| `xrdp_reconnect_validated` | `false` | Obligatoire à `true` pour passer `xrdp_kill_disconnected` à `false`. |
| `xrdp_disconnected_timelimit` | `300` | Secondes avant fermeture d'une session déconnectée (1 à 900 exigé en mode reconnexion). |
| `xrdp_idle_timelimit` | `0` | Déconnexion après inactivité (0 = jamais). |
| `xrdp_session_policy` | `Default` | Politique d'identité de session de sesman. |
| `xrdp_max_login_retry` | `4` | Tentatives de connexion. |
| `xrdp_allowed_group` | `""` | Groupe Unix seul autorisé à se connecter ; vide = pas de restriction de groupe. |
| `xrdp_desktop_packages` | xrdp, xorgxrdp, XFCE… | Paquets du bureau. |
| `xrdp_extra_packages` | `[]` | Applications supplémentaires. |
| `xrdp_session_command` | `startxfce4` | Commande de bureau. |
| `xrdp_software_rendering` | `true` | Rendu OpenGL logiciel (llvmpipe). |
| `xrdp_reap_session_on_logout` | `true` | `loginctl kill-session` à la sortie du bureau. |
| `xrdp_remove_power_manager` | `true` | Retire `xfce4-power-manager` et son greffon de panneau. |
| `xrdp_audio_enabled` | `false` | Redirection audio PipeWire (remplace PulseAudio). |
| `xrdp_audio_conflicting_packages` | `[pulseaudio]` | Paquets retirés avant PipeWire. |
| `xrdp_audio_packages` | pipewire, pipewire-pulseaudio, wireplumber, pipewire-module-xrdp | Pile audio. |
| `xrdp_audio_clock_rate` / `xrdp_audio_quantum` | `44100` / `2048` | Fréquence et quantum du graphe PipeWire. |
| `xrdp_firewall_open` | `false` | Le pare-feu n'est modifié que si `true`. |
| `xrdp_firewall_zone` | `public` | Zone firewalld. |
| `xrdp_firewall_sources` | `[]` | Réseaux autorisés ; vide = toute la zone. |
| `xrdp_service_enabled` / `xrdp_service_state` | `true` / `started` | État des services. |

La connexion RDP de root n'est pas réglable : elle est toujours refusée.

## Exemple

```yaml
- name: Postes de bureau à distance xrdp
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

Un playbook et un inventaire complets se trouvent dans [`examples/`](examples/)
(`examples/roles/xrdp` est un lien vers la racine du dépôt) :

```sh
ansible-galaxy collection install -r requirements.yml
cd examples
ansible-playbook -i inventory.yml site.yml
```

Côté client, la sortie audio doit être activée (Remmina : « Mode de sortie
audio » = Local ; FreeRDP : `/sound` ; client Windows : activée par défaut).

## Plateformes testées

| Plateforme | Test |
| --- | --- |
| openSUSE Leap 15.6 (image `registry.opensuse.org/opensuse/leap:15.6`) | Molecule, conteneur podman avec systemd |

Aucune autre plateforme n'est revendiquée. openSUSE Leap 16.0 n'est pas prise
en charge : ses dépôts ne fournissent ni `xorgxrdp` ni `pipewire-module-xrdp`
(constaté le 2026-11-27).

## Tests

Outils dans un environnement virtuel local :

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
export PATH="$PWD/.venv/bin:$PATH" ANSIBLE_COLLECTIONS_PATH="$PWD/.ansible/collections"
ansible-galaxy collection install -r requirements.yml containers.podman -p "$ANSIBLE_COLLECTIONS_PATH"

yamllint -s .
ansible-lint
(cd examples && ansible-playbook -i inventory.yml site.yml --syntax-check)
molecule test        # podman requis
```

Le scénario Molecule (`molecule/default`) construit une image Leap 15.6 avec
systemd, applique le rôle avec l'audio et la restriction de groupe activés,
le rejoue pour vérifier qu'aucune tâche ne change, puis vérifie :

- `xrdp` et `xrdp-sesman` actifs et activés, port 3389 à l'écoute ;
- les clés posées dans `xrdp.ini` et `sesman.ini`, et la conservation des
  sections non gérées ;
- les droits de la clé privée ;
- par une sonde de négociation RDP (`molecule/default/files/rdp_neg_probe.py`),
  qu'une demande en sécurité RDP historique est refusée et qu'une demande TLS
  aboutit à une poignée de main TLS 1.2 ou 1.3 ;
- la présence du module audio et de la configuration PipeWire.

Le workflow [`.github/workflows/ci.yml`](.github/workflows/ci.yml) enchaîne
yamllint, ansible-lint, la vérification de syntaxe et Molecule.

## Limites

- Le conteneur de test n'a ni session graphique réelle ni client RDP complet :
  l'ouverture d'un bureau XFCE et le son de bout en bout ne sont pas testés
  automatiquement.
- La partie firewalld n'est pas exercée par Molecule (firewalld ne tourne pas
  dans le conteneur rootless) ; seule sa syntaxe est vérifiée.
- Le certificat auto-signé chiffre le flux sans authentifier le serveur ;
  fournir un certificat émis par une autorité de confiance en production.
- `xrdp_tls_ciphers` et la liste de protocoles sont transmis tels quels à
  xrdp ; leur effet dépend de la version d'OpenSSL de la cible.
- Le redimensionnement dynamique du bureau n'est pas configuré : l'option
  `enable_dynamic_resizing` est absente de xrdp 0.9.13, la version de
  Leap 15.6 (vérifié dans les chaînes des binaires du paquet).

### Retiré par rapport à l'usage d'origine

Ce rôle est extrait d'un déploiement plus large où il s'appuyait sur d'autres
rôles. Ont été retirés pour qu'il fonctionne seul :

- l'authentification par annuaire (PAM/SSSD, Kerberos) : ici, tout compte que
  PAM accepte localement peut se connecter, sous réserve de `xrdp_allowed_group` ;
- les dossiers personnels et partages réseau (NFS) et les raccourcis de bureau
  qui pointaient vers eux ;
- les lanceurs d'applications déposés sur le bureau et la personnalisation
  graphique de XFCE ;
- la réécriture complète de `sesman.ini` : le rôle ne modifie plus que les clés
  qu'il gère et garde le reste du fichier fourni par le paquet.

## Licence

Aucune licence n'est encore choisie pour ce dépôt.
