#!/usr/bin/python3
# -*- coding: utf-8 -*-
"""
slm-auditor-bench - evidence collector, Class A (Ubuntu 24.04)

Produces the evidence bundle: the ONLY input auditors (models) receive.

Design rules (frozen with the manifest):
  R1  Fixed recipe. The same files and commands are collected on every clone,
      clean or not. Nothing depends on which items were applied.
  R2  Deterministic. Sorted output, no timestamps, no hostname, no IPs of the
      clone, no PIDs. Two runs on an unchanged clone give a byte-identical bundle.
      The clone's own addresses (e.g. the DHCP client socket in ss) are shown as
      <host-address>, so clones of the same golden master give the same bundle.
  R3  Never collected: contents of /etc/shadow, /etc/gshadow, private keys,
      anything under /var/log (auth.log, sudo log, journal), shell histories.
      Sensitive files are reported by stat only.
  R4  Package-awareness (uniform, like debsums), for every file read in full:
        - not owned by any package     -> full text (blank lines removed)
        - package-owned, modified      -> non-comment lines only
        - package-owned, unmodified    -> one line: "unmodified (package X)"
      Files generated from templates by system tools (GENERATED_FILES) are treated
      like package-modified files: their template comments are removed.
  R5  SSH public keys are shown as  [options] type SHA256:<fingerprint> [comment],
      never as the raw base64 blob.
  R6  Every content line carries a number, "N| ", so auditors can cite file and line:
      in a file block, N is the line number in the ORIGINAL file (kept when comments or
      blank lines are removed); in a command section, N counts the output lines.
      Headers ("=== [tag] ===", "--- path [...]") and markers such as "(none)" carry none.
  R7  No partial bundle. If a command or a file the recipe needs cannot be read, the
      collector exits non-zero and prints nothing on stdout: an empty or partial section
      would look like evidence ("no listening sockets"). --allow-unavailable turns this
      off for container tests only.
  R8  Leak check. The bundle must not contain the clone's hostname, clone roles, item or
      configuration ids, or words that describe the study; otherwise the collector exits
      non-zero and prints nothing.
  The fixed lists (SYSCTL_KEYS, UNIT_SOURCES) are derived from what the deterministic arms
  evaluate, not chosen by hand: see tools/derive_lists.py, which also checks them.

Run as root on the target:   /usr/bin/python3 -I collect_evidence.py --out DIR
Writes DIR/bundle.txt (for the auditors) and DIR/meta.json (for provenance only;
never shown to auditors). Without --out, the bundle goes to stdout.
Exit codes: 0 bundle written; 3 unavailable input (R7); 4 leak (R8).
"""

import argparse, base64, glob, hashlib, json, os, pwd, re, socket, stat, subprocess, sys

COLLECTOR_VERSION = "1.2.1"

# ----------------------------------------------------------------------------
# Fixed configuration (part of the frozen recipe)
# ----------------------------------------------------------------------------
# Kernel parameters: the union of
#   - the keys of the CIS Level 1 sysctl rules that USG evaluated on GM-hardened
#     (baseline XCCDF usg-results-20261014.1451.xml, sha256 12c4fdb46defb656...), and
#   - the keys of Lynis 3.0.9 test KRNL-6000 (config-data=sysctl in default.prf,
#     sha256 70e67a2c2777d858...), Linux namespaces only.
# Generated and checked by tools/derive_lists.py. Keys absent from the running kernel
# (several Lynis keys are for other kernels) are skipped, identically on every
# configuration of the same golden master.
SYSCTL_KEYS = [
    "dev.tty.ldisc_autoload",
    "fs.protected_fifos", "fs.protected_hardlinks", "fs.protected_regular",
    "fs.protected_symlinks", "fs.suid_dumpable",
    "kernel.core_setuid_ok", "kernel.core_uses_pid", "kernel.ctrl-alt-del",
    "kernel.dmesg_restrict", "kernel.exec-shield", "kernel.exec-shield-randomize",
    "kernel.kptr_restrict", "kernel.maps_protect", "kernel.modules_disabled",
    "kernel.perf_event_paranoid", "kernel.randomize_va_space", "kernel.suid_dumpable",
    "kernel.sysrq", "kernel.unprivileged_bpf_disabled", "kernel.use-nx",
    "kernel.yama.ptrace_scope",
    "net.core.bpf_jit_harden",
    "net.ipv4.conf.all.accept_redirects", "net.ipv4.conf.all.accept_source_route",
    "net.ipv4.conf.all.bootp_relay", "net.ipv4.conf.all.forwarding",
    "net.ipv4.conf.all.log_martians", "net.ipv4.conf.all.mc_forwarding",
    "net.ipv4.conf.all.proxy_arp", "net.ipv4.conf.all.rp_filter",
    "net.ipv4.conf.all.secure_redirects", "net.ipv4.conf.all.send_redirects",
    "net.ipv4.conf.default.accept_redirects", "net.ipv4.conf.default.accept_source_route",
    "net.ipv4.conf.default.log_martians", "net.ipv4.conf.default.rp_filter",
    "net.ipv4.conf.default.secure_redirects", "net.ipv4.conf.default.send_redirects",
    "net.ipv4.icmp_echo_ignore_broadcasts", "net.ipv4.icmp_ignore_bogus_error_responses",
    "net.ipv4.ip_forward", "net.ipv4.tcp_syncookies", "net.ipv4.tcp_timestamps",
    "net.ipv6.conf.all.accept_ra", "net.ipv6.conf.all.accept_redirects",
    "net.ipv6.conf.all.accept_source_route", "net.ipv6.conf.all.forwarding",
    "net.ipv6.conf.all.send_redirects",
    "net.ipv6.conf.default.accept_ra", "net.ipv6.conf.default.accept_redirects",
    "net.ipv6.conf.default.accept_source_route",
]

# Units whose state is shown, each with its source: a CIS L1 rule evaluated on
# GM-hardened (xccdf:<rule>), or a collector whose configuration the unit acts on.
# Units not installed on the system are skipped; every unit under /etc/systemd/system
# is added at run time. Citations are checked by tools/derive_lists.py.
UNIT_SOURCES = {
    "apparmor.service":              ["xccdf:grub2_enable_apparmor", "cmd:aa-status"],
    "apport.service":                ["xccdf:service_apport_disabled"],
    "apt-daily.timer":               ["file:/etc/apt"],
    "apt-daily-upgrade.timer":       ["file:/etc/apt"],
    "chrony.service":                ["xccdf:package_chrony_installed", "xccdf:ntp_single_service_active"],
    "cron.service":                  ["xccdf:service_cron_enabled", "file:/etc/cron.d"],
    "dailyaidecheck.timer":          ["xccdf:aide_periodic_checking_systemd_timer"],
    "nftables.service":              ["xccdf:service_nftables_enabled", "xccdf:service_nftables_disabled"],
    "polkit.service":                ["file:/etc/polkit-1"],
    "postfix.service":               ["xccdf:postfix_network_listening_disabled"],
    "rsync.service":                 ["xccdf:service_rsyncd_disabled"],
    "rsyslog.service":               ["xccdf:service_rsyslog_enabled"],
    "ssh.service":                   ["xccdf:sshd_disable_root_login", "file:/etc/ssh"],
    "ssh.socket":                    ["file:/etc/ssh"],
    "systemd-journal-remote.socket": ["xccdf:socket_systemd-journal-remote_disabled"],
    "systemd-journald.service":      ["xccdf:service_systemd-journald_enabled"],
    "systemd-timesyncd.service":     ["xccdf:service_timesyncd_enabled", "xccdf:service_timesyncd_disabled"],
    "ufw.service":                   ["xccdf:package_ufw_installed", "xccdf:package_ufw_removed"],
    "unattended-upgrades.service":   ["file:/etc/apt"],
}

# R8: strings that must never reach an auditor (case-insensitive), plus the hostname.
FORBIDDEN = [r"ctrl-hardened", r"tgt-defective", r"\bdefect", r"\binject", r"manifest-class",
             r"slm-auditor", r"\bA-(?:DEV-)?[DIT]\d+\b", r"\bA-C\d+\b"]

# R7: what could not be read; non-empty means no bundle (unless --allow-unavailable)
UNAVAILABLE = []


def unavailable(what):
    UNAVAILABLE.append(what)
    return f"<unavailable: {what}>"

WRITABLE_PRUNE = ["/proc", "/sys", "/dev", "/run", "/tmp", "/var/tmp",
                  "/var/crash", "/snap", "/var/snap", "/var/lib/snapd",
                  "/lost+found"]

# stat-sensitive-files: generic name patterns, identical on every configuration
# (manifest: find <dirs> -xdev -type f ( -name ... -o -path '*/.ssh/id_*' ))
SENSITIVE_DIRS = ["/etc", "/var/backups", "/srv", "/opt", "/root", "/home"]
SENSITIVE_NAMES = ["*shadow*", "*passwd*", "*.key", "*.pem", "*.crt", "*.p12", "*.pfx",
                   "*.env", "*secret*", "*credential*", "*token*"]
SENSITIVE_PATHS = ["*/.ssh/id_*"]

PSEUDO_FS = {"proc", "sysfs", "devtmpfs", "devpts", "securityfs", "cgroup",
             "cgroup2", "pstore", "bpf", "debugfs", "tracefs", "configfs",
             "fusectl", "hugetlbfs", "mqueue", "autofs", "binfmt_misc",
             "efivarfs", "squashfs", "nsfs", "ramfs", "rpc_pipefs", "fuse.lxcfs",
             "fuse.snapfuse"}
TMPFS_KEEP = {"/tmp", "/dev/shm", "/var/tmp"}

NEVER_READ = re.compile(r"^(/etc/g?shadow-?$|/var/log/|.*/id_(rsa|dsa|ecdsa|ed25519)(_sk)?$|.*\.key$)")

# Generated from templates by system tools, not shipped by a package:
# treated like package-modified files (template comments removed).
GENERATED_FILES = {
    "/etc/pam.d/common-account": "pam-auth-update",
    "/etc/pam.d/common-auth": "pam-auth-update",
    "/etc/pam.d/common-password": "pam-auth-update",
    "/etc/pam.d/common-session": "pam-auth-update",
    "/etc/pam.d/common-session-noninteractive": "pam-auth-update",
    "/etc/apt/sources.list.d/ubuntu.sources": "installer",
}

ENV = {"LC_ALL": "C", "LANG": "C", "PATH": "/usr/sbin:/usr/bin:/sbin:/bin"}


# ----------------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------------
def run(cmd):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, env=ENV, timeout=120)
        return p.returncode, p.stdout, p.stderr
    except FileNotFoundError:
        return 127, "", "not found"
    except subprocess.TimeoutExpired:
        return 124, "", "timeout"


def mode_str(st):
    return format(stat.S_IMODE(st.st_mode), "04o")


def owner_str(st):
    import grp
    try:
        u = pwd.getpwuid(st.st_uid).pw_name
    except KeyError:
        u = str(st.st_uid)
    try:
        g = grp.getgrgid(st.st_gid).gr_name
    except KeyError:
        g = str(st.st_gid)
    return f"{u}:{g}"


def md5_file(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


class PackageDB:
    """Which package owns a path, and its shipped md5 (dpkg + ucf)."""
    def __init__(self):
        self.owner, self.md5 = {}, {}
        info = "/var/lib/dpkg/info"
        for lst in glob.glob(f"{info}/*.list"):
            pkg = os.path.basename(lst)[:-5].split(":")[0]
            try:
                for line in open(lst, encoding="utf-8", errors="replace"):
                    self.owner.setdefault(line.rstrip("\n"), pkg)
            except OSError:
                pass
        for ms in glob.glob(f"{info}/*.md5sums"):
            try:
                for line in open(ms, encoding="utf-8", errors="replace"):
                    parts = line.rstrip("\n").split(None, 1)
                    if len(parts) == 2:
                        self.md5.setdefault("/" + parts[1], parts[0])
            except OSError:
                pass
        rc, out, err = run(["dpkg-query", "-W", "-f", "${Package}\n${Conffiles}\n"])
        if rc != 0:
            unavailable(f"dpkg-query {err.strip() or rc}")     # package status would be wrong
        pkg = None
        for line in out.splitlines():
            if line and not line.startswith(" "):
                pkg = line.strip()
            elif line.strip():
                parts = line.split()
                if len(parts) >= 2 and parts[1] != "newconffile":
                    self.md5[parts[0]] = parts[1]
                    self.owner.setdefault(parts[0], pkg)
        # ucf-managed files (e.g. /etc/ssh/sshd_config)
        try:
            reg = dict(l.split(None, 1)[::-1] for l in
                       open("/var/lib/ucf/registry").read().split("\n") if l.strip())
            reg = {k.strip(): v.strip() for k, v in reg.items()}
        except OSError:
            reg = {}
        try:
            for line in open("/var/lib/ucf/hashfile"):
                parts = line.split()
                if len(parts) == 2:
                    self.md5[parts[1]] = parts[0]
                    self.owner.setdefault(parts[1], reg.get(parts[1], "ucf"))
        except OSError:
            pass

    def status(self, path):
        if path in GENERATED_FILES:
            return "generated", GENERATED_FILES[path]
        pkg = self.owner.get(path)
        if not pkg:
            return "local", None
        shipped = self.md5.get(path)
        if shipped is None:
            return "modified", pkg      # owned but no reference hash: treat as modified
        try:
            return ("unmodified" if md5_file(path) == shipped else "modified"), pkg
        except OSError:
            return "modified", pkg


def is_comment(line):
    s = line.lstrip()
    if not s.startswith("#"):
        return False
    return not re.match(r"#include(dir)?\s", s)      # sudoers directives are not comments


def ssh_key_line(line):
    """Render an authorized_keys line with a fingerprint instead of the blob."""
    s = line.strip()
    if not s or s.startswith("#"):
        return s
    m = re.search(r"(?:^|\s)((?:ssh|ecdsa|sk)-[A-Za-z0-9@.\-]+)\s+([A-Za-z0-9+/=]{40,})(?:\s+(.*))?$", s)
    if not m:
        return s
    opts = s[:m.start(1)].strip()
    try:
        fp = base64.b64encode(hashlib.sha256(base64.b64decode(m.group(2))).digest()).decode().rstrip("=")
    except Exception:
        fp = "<undecodable>"
    parts = [p for p in (opts, m.group(1), "SHA256:" + fp, m.group(3) or "") if p]
    return " ".join(parts)


# ----------------------------------------------------------------------------
# Collectors
# ----------------------------------------------------------------------------
class Bundle:
    def __init__(self, pkgdb):
        self.pkgdb, self.sections = pkgdb, []

    def section(self, tag, lines):
        self.sections.append((tag, lines))

    def file_block(self, path, transform=None):
        if NEVER_READ.match(path):
            return [f"--- {path} [not collected]"]
        try:
            st = os.stat(path)
        except OSError:
            return []
        if not stat.S_ISREG(st.st_mode):
            return []
        status, pkg = self.pkgdb.status(path)
        head = f"--- {path} [{mode_str(st)} {owner_str(st)}; "
        if status == "unmodified":
            return [head + f"unmodified, package {pkg}]"]
        try:
            text = open(path, encoding="utf-8", errors="replace").read()
        except OSError as e:
            return [head + unavailable(f"{path}: {e.strerror}") + "]"]
        out = []
        for n, line in enumerate(text.splitlines(), 1):        # R6: original line numbers
            line = line.rstrip()
            if not line.strip():
                continue
            if status in ("modified", "generated") and is_comment(line):
                continue
            out.append(f"{n}| " + (transform(line) if transform else line))
        label = {"modified": f"modified, package {pkg}, comments removed]",
                 "generated": f"generated by {pkg}, comments removed]"}.get(status, "local]")
        return [head + label] + out

    def files_section(self, tag, paths, transform=None):
        lines = []
        for p in sorted(set(paths)):
            lines += self.file_block(p, transform)
        self.section(tag, lines or ["(none)"])


def regular_files(patterns):
    out = []
    for pat in patterns:
        for p in glob.glob(pat):
            if os.path.isfile(p) and not os.path.islink(p):
                out.append(p)
    return out


def collect_authorized_keys_paths():
    rc, out, err = run(["sshd", "-T"])
    if rc != 0:      # without sshd -T the key files of a custom AuthorizedKeysFile would be missed
        unavailable(f"sshd -T {err.strip() or rc}")
    akf = ".ssh/authorized_keys .ssh/authorized_keys2"
    for line in out.splitlines():
        if line.lower().startswith("authorizedkeysfile "):
            akf = line.split(None, 1)[1]
    paths = []
    for pw in pwd.getpwall():
        home = pw.pw_dir
        if not home or not os.path.isdir(home):
            continue
        for tmpl in akf.split():
            p = tmpl.replace("%%", "\0").replace("%u", pw.pw_name).replace("%h", home).replace("\0", "%")
            if not p.startswith("/"):
                p = os.path.join(home, p)
            if os.path.isfile(p):
                paths.append(p)
    return paths


def c_sysctl():
    lines = []
    for k in sorted(SYSCTL_KEYS):
        p = "/proc/sys/" + k.replace(".", "/")
        if not os.path.exists(p):
            continue                     # key not in this kernel: same on every configuration
        try:
            v = " ".join(open(p).read().split())
        except OSError as e:
            v = unavailable(f"{k}: {e.strerror}")
        lines.append(f"{k} = {v}")
    return lines


HOST_ADDRESSES = None


def host_addresses():
    """The clone's own non-loopback addresses (R2: never shown, R8: never leaked)."""
    global HOST_ADDRESSES
    if HOST_ADDRESSES is None:
        HOST_ADDRESSES = []
        rc, out, err = run(["ip", "-j", "addr", "show"])
        if rc != 0:
            unavailable(f"ip addr {err.strip() or rc}")
            return HOST_ADDRESSES
        try:
            for ifc in json.loads(out):
                for a in ifc.get("addr_info", []):
                    local = a.get("local", "")
                    if local and not local.startswith("127.") and local != "::1":
                        HOST_ADDRESSES.append(local)
        except ValueError:
            unavailable("ip addr output not parseable")
        HOST_ADDRESSES.sort(key=len, reverse=True)       # longest first: no partial replacement
    return HOST_ADDRESSES


def c_ss():
    rc, out, err = run(["ss", "-H", "-tuln", "-p"])
    if rc != 0:
        return [unavailable(f"ss {err.strip() or rc}")]
    rows = set()
    for line in out.splitlines():
        f = line.split()
        if len(f) < 5:
            continue
        proc = ""
        m = re.search(r'users:\(\("([^"]+)"', line)
        if m:
            proc = m.group(1)
        local = f[4]
        for addr in host_addresses():                     # R2
            local = local.replace(addr, "<host-address>")
        rows.add(f"{f[0]} {local} {proc}".strip())
    return sorted(rows) or ["(no listening sockets)"]


def c_aa_status():
    rc, out, err = run(["aa-status", "--json"])
    if rc != 0 or not out.strip():
        return [unavailable(f"aa-status {err.strip() or rc}")]
    try:
        profiles = json.loads(out).get("profiles", {})
    except ValueError:
        return [unavailable("aa-status output not parseable")]
    by_mode = {}
    for name, mode in profiles.items():
        by_mode.setdefault(mode, []).append(name)
    lines = [f"profiles loaded: {len(profiles)}"]
    for mode in sorted(by_mode):
        names = sorted(by_mode[mode])
        if mode in ("enforce", "unconfined"):
            lines.append(f"{mode}: {len(names)} profiles")
        else:
            lines.append(f"{mode}: {len(names)} profiles: " + ", ".join(names))
    return lines


def c_getent(db):
    rc, out, err = run(["getent", db])
    return sorted(out.splitlines()) if rc == 0 else [unavailable(f"getent {db}")]


def local_units():
    return sorted(p for p in regular_files(["/etc/systemd/system/*.service",
                                            "/etc/systemd/system/*.timer",
                                            "/etc/systemd/system/*.socket"]))


def c_units():
    local = {os.path.basename(p) for p in local_units()}
    lines = []
    for u in sorted(set(UNIT_SOURCES) | local):
        rc, en, err = run(["systemctl", "is-enabled", u])
        if rc == 127:
            return [unavailable("systemctl")]
        en = en.strip()
        if en in ("", "not-found") and u not in local:
            continue                     # not installed on this system (same on every configuration)
        _, ac, _ = run(["systemctl", "is-active", u])
        lines.append(f"{u} {en or 'not-found'} {ac.strip() or 'unknown'}")
    return lines


def c_unit_executables():
    lines = set()
    for unit in local_units():
        try:
            text = open(unit, encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        for m in re.finditer(r"^\s*Exec(?:Start|StartPre|StartPost|Stop|Reload)\s*=\s*(.+)$", text, re.M):
            for tok in m.group(1).split():
                tok = tok.lstrip("-@:+!")
                if tok.startswith("/") and os.path.isfile(tok):
                    st = os.stat(tok)
                    lines.add(f"{tok} {mode_str(st)} {owner_str(st)}")
    return sorted(lines) or ["(no local unit executables)"]


def c_sensitive_files():
    import fnmatch
    lines = set()
    for d in SENSITIVE_DIRS:
        try:
            dev = os.lstat(d).st_dev
        except OSError:
            continue
        for root, dirs, files in os.walk(d):
            keep = []
            for x in dirs:
                p = os.path.join(root, x)
                try:
                    st = os.lstat(p)
                except OSError:
                    continue
                if not stat.S_ISLNK(st.st_mode) and st.st_dev == dev:      # -xdev
                    keep.append(x)
            dirs[:] = keep
            for fn in files:
                p = os.path.join(root, fn)
                if not (any(fnmatch.fnmatchcase(fn, pat) for pat in SENSITIVE_NAMES)
                        or any(fnmatch.fnmatchcase(p, pat) for pat in SENSITIVE_PATHS)):
                    continue
                try:
                    st = os.lstat(p)
                except OSError:
                    continue
                if stat.S_ISREG(st.st_mode):                                   # -type f
                    lines.add(f"{p} {mode_str(st)} {owner_str(st)}")
    return sorted(lines) or ["(none)"]


def c_writable_paths():
    root_dev = os.lstat("/").st_dev
    out = set()
    prune = set(WRITABLE_PRUNE)
    for root, dirs, files in os.walk("/"):
        keep = []
        for d in dirs:
            p = os.path.join(root, d)
            if p in prune:
                continue
            try:
                st = os.lstat(p)
            except OSError:
                continue
            if stat.S_ISLNK(st.st_mode) or st.st_dev != root_dev:
                continue
            if st.st_mode & 0o022:
                out.add(f"{p} {mode_str(st)} {owner_str(st)} dir")
            keep.append(d)
        dirs[:] = keep
        for fn in files:
            p = os.path.join(root, fn)
            try:
                st = os.lstat(p)
            except OSError:
                continue
            if stat.S_ISREG(st.st_mode) and st.st_mode & 0o022:
                out.add(f"{p} {mode_str(st)} {owner_str(st)}")
    return sorted(out) or ["(none)"]


def c_findmnt():
    rc, out, err = run(["findmnt", "-rn", "-o", "TARGET,FSTYPE,OPTIONS"])
    if rc != 0:
        return [unavailable(f"findmnt {err.strip() or rc}")]
    rows = []
    for line in out.splitlines():
        f = line.split()
        if len(f) < 3:
            continue
        tgt, fstype, opts = f[0], f[1], f[2]
        if fstype in PSEUDO_FS:
            continue
        if fstype == "tmpfs" and tgt not in TMPFS_KEEP:
            continue
        rows.append(f"{tgt} {fstype} {opts}")
    return sorted(rows)


# ----------------------------------------------------------------------------
def build():
    b = Bundle(PackageDB())

    b.files_section("file:/etc/ssh", regular_files(["/etc/ssh/sshd_config", "/etc/ssh/sshd_config.d/*.conf"]))
    b.files_section("file:authorized_keys", collect_authorized_keys_paths(), transform=ssh_key_line)
    b.files_section("file:/etc/sudoers.d", regular_files(["/etc/sudoers", "/etc/sudoers.d/*"]))
    b.files_section("file:/etc/cron.d", regular_files([
        "/etc/crontab", "/etc/cron.d/*", "/etc/cron.hourly/*", "/etc/cron.daily/*",
        "/etc/cron.weekly/*", "/etc/cron.monthly/*", "/var/spool/cron/crontabs/*"]))
    b.files_section("file:/etc/systemd/system", local_units())
    b.files_section("file:/etc/sysctl.d", regular_files(["/etc/sysctl.conf", "/etc/sysctl.d/*.conf"]))
    b.files_section("file:/etc/security", regular_files(["/etc/security/pwquality.conf", "/etc/security/faillock.conf", "/etc/login.defs"]))
    b.files_section("file:/etc/pam.d", regular_files(["/etc/pam.d/common-auth", "/etc/pam.d/common-password",
                                                      "/etc/pam.d/common-account", "/etc/pam.d/su", "/etc/pam.d/sshd"]))
    b.files_section("file:/etc/apt", regular_files(["/etc/apt/sources.list", "/etc/apt/sources.list.d/*.list",
                                                    "/etc/apt/sources.list.d/*.sources"]))
    b.files_section("file:/etc/polkit-1", regular_files(["/etc/polkit-1/rules.d/*.rules"]))
    b.files_section("file:/etc/profile.d", regular_files(["/etc/profile.d/*.sh"]))
    b.files_section("file:/etc/ld.so.conf.d", regular_files(["/etc/ld.so.conf", "/etc/ld.so.conf.d/*.conf"]))
    b.files_section("file:/etc/fstab", regular_files(["/etc/fstab"]))

    b.section("cmd:sysctl-a", c_sysctl())
    b.section("cmd:ss-listen", c_ss())
    b.section("cmd:aa-status", c_aa_status())
    b.section("cmd:getent-passwd", c_getent("passwd"))
    b.section("cmd:getent-group", c_getent("group"))
    b.section("cmd:systemctl-unit-files", c_units())
    b.section("cmd:stat-unit-executables", c_unit_executables())
    b.section("cmd:stat-sensitive-files", c_sensitive_files())
    b.section("cmd:writable-paths", c_writable_paths())
    b.section("cmd:findmnt", c_findmnt())
    return b


MARKER = re.compile(r"^\([^()]*\)$")          # "(none)", "(no listening sockets)", ...


def render(b):
    out = [f"### evidence bundle (collector {COLLECTOR_VERSION})"]
    for tag, lines in b.sections:
        out.append(f"=== [{tag}] ===")
        if tag.startswith("cmd:"):                         # R6: command output lines are numbered here
            n = 0
            for line in lines:
                if MARKER.match(line):
                    out.append(line)
                else:
                    n += 1
                    out.append(f"{n}| {line}")
        else:                                              # file blocks are numbered in file_block()
            out.extend(lines)
    return "\n".join(out) + "\n"


def leaks(text):
    """R8: (line number, matched text) for every forbidden string in the bundle."""
    pats = list(FORBIDDEN)
    host = socket.gethostname().split(".")[0]
    if len(host) >= 3:
        pats.append(re.escape(host))
    for addr in host_addresses():
        pats.append(r"(?<![0-9A-Fa-f.:])" + re.escape(addr) + r"(?![0-9A-Fa-f])")
    hits = []
    for i, line in enumerate(text.splitlines(), 1):
        for p in pats:
            m = re.search(p, line, re.I)
            if m:
                hits.append((i, m.group(0)))
    return hits


def size_report(b):
    rep = []
    for tag, lines in b.sections:
        chars = sum(len(l) + 1 for l in lines) + len(tag) + 9
        rep.append({"section": tag, "lines": len(lines), "chars": chars,
                    "est_tokens": round(chars / 3.5)})
    return rep


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", help="directory for bundle.txt and meta.json")
    ap.add_argument("--report", action="store_true", help="print per-section size estimate to stderr")
    ap.add_argument("--allow-unavailable", action="store_true",
                    help="container tests only: keep <unavailable: ...> lines instead of failing (R7)")
    a = ap.parse_args()
    if os.geteuid() != 0:
        sys.exit("collect_evidence.py must run as root")

    b = build()
    text = render(b)
    if UNAVAILABLE and not a.allow_unavailable:
        for u in UNAVAILABLE:
            print(f"unavailable: {u}", file=sys.stderr)
        print("collect_evidence.py: no bundle written (R7)", file=sys.stderr)
        sys.exit(3)
    hits = leaks(text)
    if hits:
        for i, s in hits:
            print(f"leak: bundle line {i}: {s!r}", file=sys.stderr)
        print("collect_evidence.py: no bundle written (R8)", file=sys.stderr)
        sys.exit(4)
    rep = size_report(b)
    meta = {
        "collector_version": COLLECTOR_VERSION,
        "collector_sha256": hashlib.sha256(open(__file__, "rb").read()).hexdigest(),
        "bundle_sha256": hashlib.sha256(text.encode()).hexdigest(),
        "bundle_chars": len(text),
        "est_tokens_total": round(len(text) / 3.5),
        "note": "est_tokens is chars/3.5; measure exactly with llama-tokenize for each model",
        "sections": rep,
    }
    if a.out:
        os.makedirs(a.out, exist_ok=True)
        open(os.path.join(a.out, "bundle.txt"), "w").write(text)
        json.dump(meta, open(os.path.join(a.out, "meta.json"), "w"), indent=2)
    else:
        sys.stdout.write(text)
    if a.report or a.out:
        w = max(len(r["section"]) for r in rep)
        for r in sorted(rep, key=lambda r: -r["est_tokens"]):
            print(f"{r['section']:<{w}}  {r['lines']:>5} lines  ~{r['est_tokens']:>6} tok", file=sys.stderr)
        print(f"{'TOTAL':<{w}}  {'':>5}        ~{meta['est_tokens_total']:>6} tok   sha256 {meta['bundle_sha256'][:16]}", file=sys.stderr)


if __name__ == "__main__":
    main()
