#!/usr/bin/env python3
"""
WireGuard GUI - Dark modern GTK app to manage WireGuard tunnels.
Requires: python3-gi, gir1.2-gtk-3.0, policykit-1
Optional (system tray): gir1.2-ayatana-appindicator3-0.1
Setup:
  Keep setup-wireguard-gui.sh beside this file and run:
  bash setup-wireguard-gui.sh
"""

import gi
gi.require_version("Gtk", "3.0")
try:
    gi.require_version("AppIndicator3", "0.1")
    from gi.repository import AppIndicator3 as AppIndicator
    HAS_INDICATOR = True
except (ValueError, ImportError):
    HAS_INDICATOR = False

from gi.repository import Gtk, GLib, Gdk, Pango
import subprocess, os, glob, threading, re, time

WG_CONFIG_DIR    = "/etc/wireguard"
REFRESH_INTERVAL = 3000
WG_COMMAND        = "/usr/bin/wg"
WG_QUICK_COMMAND  = "/usr/bin/wg-quick"
WG_TIMEOUT        = 8

# ── CSS ───────────────────────────────────────────────────────────────────────

CSS = """
* { -gtk-icon-style: symbolic; }

window { background-color: #0f1117; }

.wg-headerbar {
    background-color: #0f1117;
    border-bottom: 1px solid rgba(255,255,255,0.06);
    padding: 14px 20px 10px;
}
.wg-title {
    font-size: 17px; font-weight: 700;
    color: #f0f0f0; letter-spacing: 0.3px;
}
.wg-subtitle { font-size: 12px; color: #555b6e; margin-top: 1px; }

.tunnel-card {
    background-color: #181c26;
    border-radius: 12px;
    border: 1px solid rgba(255,255,255,0.06);
    padding: 14px 16px;
    margin: 0 16px 10px;
}
.tunnel-card:hover {
    background-color: #1e2230;
    border-color: rgba(255,255,255,0.10);
}
.tunnel-name { font-size: 14px; font-weight: 700; color: #e8eaf0; letter-spacing: 0.2px; }
.status-dot-on  { color: #34d399; font-size: 11px; }
.status-dot-off { color: #4b5263; font-size: 11px; }
.status-text-on  { color: #34d399; font-size: 11px; }
.status-text-off { color: #4b5263; font-size: 11px; }
.transfer-label  { font-size: 11px; color: #4b5263; font-family: monospace; }

/* ── details panel ── */
.details-panel {
    background-color: #0d1020;
    border-top: 1px solid rgba(255,255,255,0.06);
    padding: 12px 20px 14px;
}
.details-row { margin-bottom: 5px; }
.details-key {
    font-size: 11px; color: #555b6e;
    min-width: 130px;
}
.details-val {
    font-size: 11px; color: #c4c9d9;
    font-family: monospace;
}
.details-header {
    font-size: 10px; font-weight: 700;
    color: #6366f1; letter-spacing: 0.8px;
    margin-bottom: 8px;
}

switch {
    background-color: #2a2f3d; border: none;
    border-radius: 100px; min-width: 44px; min-height: 24px;
    outline: none; box-shadow: none;
}
switch:checked { background-color: #6366f1; }
switch slider {
    background-color: #ffffff; border-radius: 100px;
    min-width: 20px; min-height: 20px;
    box-shadow: 0 1px 4px rgba(0,0,0,0.4);
}

.icon-btn {
    background: transparent; border: none;
    color: #555b6e; border-radius: 8px;
    padding: 4px; min-width: 0; min-height: 0;
}
.icon-btn:hover { background-color: rgba(255,255,255,0.07); color: #9ca3af; }

.statusbar { font-size: 12px; color: #555b6e; padding: 10px 20px 14px; }
.empty-label { color: #555b6e; font-size: 14px; }

.badge      { background: #6366f1; color: #fff; border-radius: 100px; font-size: 11px; font-weight: 700; padding: 1px 7px; }
.badge-zero { background: #2a2f3d; color: #555b6e; border-radius: 100px; font-size: 11px; font-weight: 700; padding: 1px 7px; }

/* ── editor dialog ── */
.editor-dialog { background-color: #0f1117; }
.editor-titlebar {
    background-color: #0f1117;
    border-bottom: 1px solid rgba(255,255,255,0.06);
    padding: 14px 18px;
}
.editor-title { font-size: 15px; font-weight: 700; color: #f0f0f0; }
.editor-subtitle { font-size: 11px; color: #555b6e; }

.field-label { font-size: 11px; color: #6366f1; font-weight: 700; letter-spacing: 0.5px; margin-bottom: 4px; }

.field-entry {
    background-color: #181c26;
    color: #e8eaf0;
    border: 1px solid rgba(255,255,255,0.08);
    border-radius: 8px;
    padding: 8px 12px;
    font-size: 13px;
    caret-color: #6366f1;
}
.field-entry:focus {
    border-color: #6366f1;
    box-shadow: 0 0 0 2px rgba(99,102,241,0.25);
}

.raw-view {
    background-color: #181c26;
    color: #a5b4fc;
    border: 1px solid rgba(255,255,255,0.08);
    border-radius: 8px;
    font-family: monospace;
    font-size: 12px;
    padding: 10px;
    caret-color: #6366f1;
}
.raw-view:focus { border-color: #6366f1; }

.tab-bar { background-color: #0f1117; border-bottom: 1px solid rgba(255,255,255,0.06); }
.tab-btn {
    background: transparent; border: none; border-bottom: 2px solid transparent;
    color: #555b6e; font-size: 12px; padding: 10px 18px; border-radius: 0;
}
.tab-btn.active { color: #a5b4fc; border-bottom-color: #6366f1; }

.action-btn {
    background-color: #6366f1; color: #fff;
    border: none; border-radius: 8px;
    font-size: 13px; font-weight: 700;
    padding: 8px 20px;
}
.action-btn:hover { background-color: #4f52d4; }

.cancel-btn {
    background-color: #1e2230; color: #9ca3af;
    border: 1px solid rgba(255,255,255,0.08); border-radius: 8px;
    font-size: 13px; padding: 8px 20px;
}
.cancel-btn:hover { background-color: #2a2f3d; }

.danger-btn {
    background-color: transparent; color: #f87171;
    border: 1px solid rgba(248,113,113,0.3); border-radius: 8px;
    font-size: 13px; padding: 8px 20px;
}
.danger-btn:hover { background-color: rgba(248,113,113,0.1); }

.section-sep { color: rgba(255,255,255,0.05); }
"""

TEMPLATE = """\
[Interface]
PrivateKey = {privkey}
Address = {address}
DNS = {dns}

[Peer]
PublicKey = {pubkey}
Endpoint = {endpoint}
AllowedIPs = {allowed}
PersistentKeepalive = 25
"""

# ── helpers ───────────────────────────────────────────────────────────────────

def get_configs():
    files = glob.glob(os.path.join(WG_CONFIG_DIR, "*.conf"))
    return sorted(os.path.basename(f)[:-5] for f in files)

def _format_bytes(value):
    """Format a WireGuard byte counter without depending on wg's locale."""
    try:
        size = float(value)
    except (TypeError, ValueError):
        return "0 B"
    units = ("B", "KiB", "MiB", "GiB", "TiB")
    unit = units[0]
    for unit in units:
        if size < 1024 or unit == units[-1]:
            break
        size /= 1024
    if unit == "B":
        return f"{int(size)} {unit}"
    return f"{size:.1f} {unit}"

def _format_handshake(timestamp):
    try:
        timestamp = int(timestamp)
    except (TypeError, ValueError):
        return "—"
    if timestamp <= 0:
        return "Never"
    seconds = max(0, int(time.time()) - timestamp)
    if seconds < 60:
        return f"{seconds} second{'s' if seconds != 1 else ''} ago"
    minutes = seconds // 60
    if minutes < 60:
        return f"{minutes} minute{'s' if minutes != 1 else ''} ago"
    hours = minutes // 60
    if hours < 24:
        return f"{hours} hour{'s' if hours != 1 else ''} ago"
    days = hours // 24
    return f"{days} day{'s' if days != 1 else ''} ago"

def parse_wg_dump(out):
    """Parse the stable, tab-separated output from `wg show all dump`."""
    snapshot = {}
    for line in out.splitlines():
        fields = line.split("\t")
        if len(fields) < 5:
            continue
        tunnel = fields[0]
        details = snapshot.setdefault(tunnel, {
            "endpoint": "—", "handshake": "—",
            "rx": "0 B", "tx": "0 B", "_handshake_ts": 0,
            "_rx_bytes": 0, "_tx_bytes": 0,
        })

        # Interface rows have 5 fields; peer rows have 9 fields when
        # `all dump` is used. Sum counters when a tunnel has several peers.
        if len(fields) >= 9:
            endpoint = fields[3]
            if details["endpoint"] == "—" and endpoint not in ("", "(none)"):
                details["endpoint"] = endpoint
            try:
                handshake_ts = int(fields[5])
            except ValueError:
                handshake_ts = 0
            details["_handshake_ts"] = max(details["_handshake_ts"], handshake_ts)
            try:
                details["_rx_bytes"] += int(fields[6])
                details["_tx_bytes"] += int(fields[7])
            except ValueError:
                pass

    for details in snapshot.values():
        details["handshake"] = _format_handshake(details.pop("_handshake_ts"))
        details["rx"] = _format_bytes(details.pop("_rx_bytes"))
        details["tx"] = _format_bytes(details.pop("_tx_bytes"))
    return snapshot

def get_wg_snapshot():
    """Return all active interfaces and stats in one bounded sudo call."""
    try:
        result = subprocess.run(
            ["sudo", "-n", WG_COMMAND, "show", "all", "dump"],
            capture_output=True, text=True, timeout=WG_TIMEOUT
        )
    except subprocess.TimeoutExpired:
        return None, "Timed out while reading WireGuard status."
    except OSError as e:
        return None, str(e)
    if result.returncode != 0:
        message = result.stderr.strip() or "Could not read WireGuard status."
        return None, message
    return parse_wg_dump(result.stdout), None

def get_active_tunnels():
    snapshot, _error = get_wg_snapshot()
    return set(snapshot) if snapshot is not None else set()

def get_peer_details(tunnel):
    snapshot, _error = get_wg_snapshot()
    return snapshot.get(tunnel) if snapshot is not None else None

def get_transfer(tunnel):
    details = get_peer_details(tunnel)
    if not details:
        return None
    return details["rx"], details["tx"]

def read_config(name):
    path = os.path.join(WG_CONFIG_DIR, f"{name}.conf")
    try:
        with open(path) as f:
            return f.read()
    except PermissionError:
        # try via pkexec cat
        try:
            return subprocess.check_output(
                ["pkexec", "cat", path], stderr=subprocess.DEVNULL
            ).decode()
        except Exception:
            return ""
    except Exception:
        return ""

def write_config(name, content, callback):
    """Write config via pkexec tee (PolicyKit may request authentication)."""
    path = os.path.join(WG_CONFIG_DIR, f"{name}.conf")
    def _write():
        try:
            result = subprocess.run(
                ["pkexec", "tee", path],
                input=content, capture_output=True, text=True, timeout=30
            )
            ok  = result.returncode == 0
            msg = (result.stdout + result.stderr).strip()
            GLib.idle_add(callback, ok, msg)
        except Exception as e:
            GLib.idle_add(callback, False, str(e))
    threading.Thread(target=_write, daemon=True).start()

def delete_config(name, callback):
    path = os.path.join(WG_CONFIG_DIR, f"{name}.conf")
    def _del():
        try:
            result = subprocess.run(
                ["pkexec", "rm", path],
                capture_output=True, text=True, timeout=15
            )
            ok  = result.returncode == 0
            msg = (result.stdout + result.stderr).strip()
            GLib.idle_add(callback, ok, msg)
        except Exception as e:
            GLib.idle_add(callback, False, str(e))
    threading.Thread(target=_del, daemon=True).start()

def run_wg(action, tunnel, callback):
    def _run():
        try:
            result = subprocess.run(
                ["sudo", "-n", WG_QUICK_COMMAND, action, tunnel],
                capture_output=True, text=True, timeout=30
            )
            ok  = result.returncode == 0
            msg = (result.stdout + result.stderr).strip()
            GLib.idle_add(callback, ok, msg)
        except subprocess.TimeoutExpired:
            GLib.idle_add(callback, False, "Command timed out.")
        except FileNotFoundError:
            GLib.idle_add(callback, False, "sudo or wg-quick was not found.")
        except Exception as e:
            GLib.idle_add(callback, False, str(e))
    threading.Thread(target=_run, daemon=True).start()

def parse_config(raw):
    """Extract common fields from a wg config string."""
    def g(pattern, text, default=""):
        m = re.search(pattern, text, re.IGNORECASE | re.MULTILINE)
        return m.group(1).strip() if m else default
    return {
        "privkey":  g(r"^\s*PrivateKey\s*=\s*(.+)", raw),
        "address":  g(r"^\s*Address\s*=\s*(.+)", raw),
        "dns":      g(r"^\s*DNS\s*=\s*(.+)", raw),
        "pubkey":   g(r"^\s*PublicKey\s*=\s*(.+)", raw),
        "endpoint": g(r"^\s*Endpoint\s*=\s*(.+)", raw),
        "allowed":  g(r"^\s*AllowedIPs\s*=\s*(.+)", raw),
        "keepalive":g(r"^\s*PersistentKeepalive\s*=\s*(.+)", raw),
    }

def build_config_from_fields(f):
    lines = ["[Interface]"]
    if f["privkey"]:  lines.append(f"PrivateKey = {f['privkey']}")
    if f["address"]:  lines.append(f"Address = {f['address']}")
    if f["dns"]:      lines.append(f"DNS = {f['dns']}")
    lines += ["", "[Peer]"]
    if f["pubkey"]:   lines.append(f"PublicKey = {f['pubkey']}")
    if f["endpoint"]: lines.append(f"Endpoint = {f['endpoint']}")
    if f["allowed"]:  lines.append(f"AllowedIPs = {f['allowed']}")
    if f["keepalive"]:lines.append(f"PersistentKeepalive = {f['keepalive']}")
    return "\n".join(lines) + "\n"

# ── config editor dialog ───────────────────────────────────────────────────────

class ConfigEditor(Gtk.Dialog):
    def __init__(self, parent, name=None):
        super().__init__(transient_for=parent, modal=True)
        self.set_default_size(520, 560)
        self.set_border_width(0)
        self.get_style_context().add_class("editor-dialog")
        self.get_content_area().set_spacing(0)
        self.get_content_area().set_border_width(0)
        self.existing_name = name
        self.is_new = name is None
        self._sync_blocked = False

        # remove default dialog action area
        self.get_action_area().set_visible(False)

        raw = read_config(name) if name else ""
        fields = parse_config(raw)

        # ── title bar ──
        tb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        tb.get_style_context().add_class("editor-titlebar")
        t_row = Gtk.Box(spacing=8)
        t_lbl = Gtk.Label()
        t_lbl.set_markup(f'<b>{"New Tunnel" if self.is_new else "Edit — " + name}</b>')
        t_lbl.get_style_context().add_class("editor-title")
        t_lbl.set_xalign(0)
        t_row.pack_start(t_lbl, True, True, 0)
        tb.pack_start(t_row, False, False, 0)
        if not self.is_new:
            sub = Gtk.Label(label=os.path.join(WG_CONFIG_DIR, f"{name}.conf"))
            sub.get_style_context().add_class("editor-subtitle")
            sub.set_xalign(0)
            tb.pack_start(sub, False, False, 2)
        self.get_content_area().pack_start(tb, False, False, 0)

        # ── tab bar ──
        tab_bar = Gtk.Box()
        tab_bar.get_style_context().add_class("tab-bar")
        self.tab_form = Gtk.Button(label="Form")
        self.tab_raw  = Gtk.Button(label="Raw")
        for btn in (self.tab_form, self.tab_raw):
            btn.get_style_context().add_class("tab-btn")
            tab_bar.pack_start(btn, False, False, 0)
        self.tab_form.get_style_context().add_class("active")
        self.tab_form.connect("clicked", lambda _: self._show_tab("form"))
        self.tab_raw.connect("clicked",  lambda _: self._show_tab("raw"))
        self.get_content_area().pack_start(tab_bar, False, False, 0)

        # ── notebook (no tabs shown — we drive it manually) ──
        self.nb = Gtk.Notebook()
        self.nb.set_show_tabs(False)
        self.nb.set_show_border(False)
        self.get_content_area().pack_start(self.nb, True, True, 0)

        # ── PAGE 0: form ──
        form_scroll = Gtk.ScrolledWindow()
        form_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        form_grid = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        form_grid.set_border_width(18)
        form_grid.set_spacing(14)

        # tunnel name (only editable for new)
        self.f_name = self._field(form_grid, "TUNNEL NAME",
            placeholder="e.g. wg0", value=name or "")
        self.f_name.set_sensitive(self.is_new)

        self._sep(form_grid, "[Interface]")
        self.f_privkey  = self._field(form_grid, "PRIVATE KEY",   placeholder="base64 private key",    value=fields["privkey"])
        self.f_address  = self._field(form_grid, "ADDRESS",        placeholder="10.0.0.2/24",            value=fields["address"])
        self.f_dns      = self._field(form_grid, "DNS (optional)", placeholder="1.1.1.1",                value=fields["dns"])

        self._sep(form_grid, "[Peer]")
        self.f_pubkey   = self._field(form_grid, "PUBLIC KEY",     placeholder="base64 server public key", value=fields["pubkey"])
        self.f_endpoint = self._field(form_grid, "ENDPOINT",       placeholder="vpn.example.com:51820",   value=fields["endpoint"])
        self.f_allowed  = self._field(form_grid, "ALLOWED IPs",    placeholder="0.0.0.0/0, ::/0",        value=fields["allowed"])
        self.f_keepalive= self._field(form_grid, "KEEPALIVE (s)",  placeholder="25",                      value=fields["keepalive"])

        form_scroll.add(form_grid)
        self.nb.append_page(form_scroll, None)

        # ── PAGE 1: raw ──
        raw_scroll = Gtk.ScrolledWindow()
        raw_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        raw_box = Gtk.Box()
        raw_box.set_border_width(18)
        self.raw_buf = Gtk.TextBuffer()
        self.raw_buf.set_text(raw or TEMPLATE.format(
            privkey="", address="", dns="1.1.1.1",
            pubkey="", endpoint="", allowed="0.0.0.0/0, ::/0"
        ))
        tv = Gtk.TextView.new_with_buffer(self.raw_buf)
        tv.get_style_context().add_class("raw-view")
        tv.set_monospace(True)
        tv.set_wrap_mode(Gtk.WrapMode.NONE)
        raw_box.pack_start(tv, True, True, 0)
        raw_scroll.add(raw_box)
        self.nb.append_page(raw_scroll, None)

        # sync form→raw when any field changes
        for entry in (self.f_name, self.f_privkey, self.f_address, self.f_dns,
                      self.f_pubkey, self.f_endpoint, self.f_allowed, self.f_keepalive):
            entry.connect("changed", self._form_to_raw)

        # sync raw→form when raw buffer changes
        self.raw_buf.connect("changed", self._raw_to_form)

        # ── bottom action bar ──
        bar = Gtk.Box(spacing=8)
        bar.set_border_width(14)
        bar.set_margin_start(4)
        bar.set_margin_end(4)

        if not self.is_new:
            del_btn = Gtk.Button(label="Delete")
            del_btn.get_style_context().add_class("danger-btn")
            del_btn.connect("clicked", self._on_delete)
            bar.pack_start(del_btn, False, False, 0)

        cancel_btn = Gtk.Button(label="Cancel")
        cancel_btn.get_style_context().add_class("cancel-btn")
        cancel_btn.connect("clicked", lambda _: self.response(Gtk.ResponseType.CANCEL))

        save_btn = Gtk.Button(label="Save tunnel")
        save_btn.get_style_context().add_class("action-btn")
        save_btn.connect("clicked", self._on_save)

        bar.pack_end(save_btn,   False, False, 0)
        bar.pack_end(cancel_btn, False, False, 0)
        self.get_content_area().pack_start(bar, False, False, 0)

        self.show_all()

    # ── helpers ──

    def _field(self, parent, label_text, placeholder="", value=""):
        lbl = Gtk.Label(label=label_text)
        lbl.get_style_context().add_class("field-label")
        lbl.set_xalign(0)
        parent.pack_start(lbl, False, False, 0)
        entry = Gtk.Entry()
        entry.get_style_context().add_class("field-entry")
        entry.set_placeholder_text(placeholder)
        if value:
            entry.set_text(value)
        parent.pack_start(entry, False, False, 0)
        return entry

    def _sep(self, parent, text):
        box = Gtk.Box(spacing=8)
        box.set_margin_top(6)
        lbl = Gtk.Label(label=text)
        lbl.set_markup(f'<span foreground="#6366f1" font_weight="bold" font_size="small">{text}</span>')
        sep1 = Gtk.Separator()
        sep1.get_style_context().add_class("section-sep")
        sep1.set_valign(Gtk.Align.CENTER)
        sep2 = Gtk.Separator()
        sep2.get_style_context().add_class("section-sep")
        sep2.set_valign(Gtk.Align.CENTER)
        box.pack_start(sep1, True, True, 0)
        box.pack_start(lbl,  False, False, 6)
        box.pack_start(sep2, True, True, 0)
        parent.pack_start(box, False, False, 0)

    def _show_tab(self, which):
        for btn in (self.tab_form, self.tab_raw):
            btn.get_style_context().remove_class("active")
        if which == "form":
            self.nb.set_current_page(0)
            self.tab_form.get_style_context().add_class("active")
        else:
            self._form_to_raw()
            self.nb.set_current_page(1)
            self.tab_raw.get_style_context().add_class("active")

    def _form_to_raw(self, *_):
        if self._sync_blocked:
            return
        self._sync_blocked = True
        content = build_config_from_fields({
            "privkey":   self.f_privkey.get_text(),
            "address":   self.f_address.get_text(),
            "dns":       self.f_dns.get_text(),
            "pubkey":    self.f_pubkey.get_text(),
            "endpoint":  self.f_endpoint.get_text(),
            "allowed":   self.f_allowed.get_text(),
            "keepalive": self.f_keepalive.get_text(),
        })
        self.raw_buf.set_text(content)
        self._sync_blocked = False

    def _raw_to_form(self, *_):
        if self._sync_blocked:
            return
        self._sync_blocked = True
        raw = self.raw_buf.get_text(
            self.raw_buf.get_start_iter(),
            self.raw_buf.get_end_iter(), True
        )
        f = parse_config(raw)
        for entry, key in (
            (self.f_privkey,   "privkey"),
            (self.f_address,   "address"),
            (self.f_dns,       "dns"),
            (self.f_pubkey,    "pubkey"),
            (self.f_endpoint,  "endpoint"),
            (self.f_allowed,   "allowed"),
            (self.f_keepalive, "keepalive"),
        ):
            entry.set_text(f[key])
        self._sync_blocked = False

    def get_tunnel_name(self):
        return self.f_name.get_text().strip()

    def get_raw_content(self):
        return self.raw_buf.get_text(
            self.raw_buf.get_start_iter(),
            self.raw_buf.get_end_iter(), True
        )

    def _validate(self):
        name = self.get_tunnel_name()
        if not name:
            self._err("Tunnel name is required.")
            return False
        if not re.match(r'^[a-zA-Z0-9_\-]+$', name):
            self._err("Tunnel name may only contain letters, numbers, - and _")
            return False
        raw = self.get_raw_content()
        if "[Interface]" not in raw:
            self._err("Config must contain an [Interface] section.")
            return False
        return True

    def _err(self, msg):
        dlg = Gtk.MessageDialog(
            transient_for=self, modal=True,
            message_type=Gtk.MessageType.ERROR,
            buttons=Gtk.ButtonsType.CLOSE,
            text="Validation error"
        )
        dlg.format_secondary_text(msg)
        dlg.run(); dlg.destroy()

    def _on_save(self, _):
        if not self._validate():
            return
        name    = self.get_tunnel_name()
        content = self.get_raw_content()
        # Check for name collision on new tunnels
        if self.is_new:
            existing = get_configs()
            if name in existing:
                self._err(f"A tunnel named '{name}' already exists.")
                return
        self.set_sensitive(False)
        write_config(name, content, self._on_save_done)

    def _on_save_done(self, ok, msg):
        self.set_sensitive(True)
        if ok:
            self.response(Gtk.ResponseType.OK)
        else:
            dlg = Gtk.MessageDialog(
                transient_for=self, modal=True,
                message_type=Gtk.MessageType.ERROR,
                buttons=Gtk.ButtonsType.CLOSE,
                text="Failed to save config"
            )
            dlg.format_secondary_text(
                msg or "Could not write to /etc/wireguard/.\n\n"
                "Make sure pkexec and the sudoers rule for tee are set up."
            )
            dlg.run(); dlg.destroy()

    def _on_delete(self, _):
        confirm = Gtk.MessageDialog(
            transient_for=self, modal=True,
            message_type=Gtk.MessageType.WARNING,
            buttons=Gtk.ButtonsType.NONE,
            text=f"Delete tunnel '{self.existing_name}'?"
        )
        confirm.format_secondary_text(
            "This will permanently remove the config file. "
            "Make sure the tunnel is disconnected first."
        )
        confirm.add_button("Cancel", Gtk.ResponseType.CANCEL)
        confirm.add_button("Delete", Gtk.ResponseType.ACCEPT)
        confirm.get_widget_for_response(Gtk.ResponseType.ACCEPT) \
               .get_style_context().add_class("danger-btn")
        resp = confirm.run(); confirm.destroy()
        if resp != Gtk.ResponseType.ACCEPT:
            return
        self.set_sensitive(False)
        delete_config(self.existing_name, self._on_delete_done)

    def _on_delete_done(self, ok, msg):
        self.set_sensitive(True)
        if ok:
            self.response(Gtk.ResponseType.REJECT)   # reuse REJECT to signal "deleted"
        else:
            dlg = Gtk.MessageDialog(
                transient_for=self, modal=True,
                message_type=Gtk.MessageType.ERROR,
                buttons=Gtk.ButtonsType.CLOSE,
                text="Failed to delete config"
            )
            dlg.format_secondary_text(msg or "Unknown error.")
            dlg.run(); dlg.destroy()


# ── main window ───────────────────────────────────────────────────────────────

class WireGuardApp(Gtk.Window):
    def __init__(self):
        super().__init__(title="WireGuard")
        self.set_default_size(400, -1)
        self.set_resizable(False)
        self.connect("delete-event", lambda *_: Gtk.main_quit())

        provider = Gtk.CssProvider()
        provider.load_from_data(CSS.encode("utf-8"))
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(), provider,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )

        self.tunnel_rows = {}
        self.active = set()
        self.busy   = set()
        self._refresh_running = False
        self._refresh_pending = False

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.add(root)

        # ── header ──
        hdr = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        hdr.get_style_context().add_class("wg-headerbar")

        top_row = Gtk.Box(spacing=8)
        icon = Gtk.Image.new_from_icon_name("network-vpn", Gtk.IconSize.BUTTON)
        icon.set_pixel_size(18)
        title_lbl = Gtk.Label(label="WireGuard")
        title_lbl.get_style_context().add_class("wg-title")
        title_lbl.set_xalign(0)

        self.badge_lbl = Gtk.Label(label="0")
        self.badge_lbl.get_style_context().add_class("badge-zero")

        add_btn = Gtk.Button()
        add_btn.get_style_context().add_class("icon-btn")
        add_btn.add(Gtk.Image.new_from_icon_name("list-add-symbolic", Gtk.IconSize.SMALL_TOOLBAR))
        add_btn.set_tooltip_text("Add tunnel")
        add_btn.connect("clicked", self._on_add)

        refresh_btn = Gtk.Button()
        refresh_btn.get_style_context().add_class("icon-btn")
        refresh_btn.add(Gtk.Image.new_from_icon_name("view-refresh-symbolic", Gtk.IconSize.SMALL_TOOLBAR))
        refresh_btn.set_tooltip_text("Refresh")
        refresh_btn.connect("clicked", lambda _: self.refresh())

        top_row.pack_start(icon,        False, False, 0)
        top_row.pack_start(title_lbl,   True,  True,  4)
        top_row.pack_start(self.badge_lbl, False, False, 0)
        top_row.pack_start(add_btn,     False, False, 0)
        top_row.pack_start(refresh_btn, False, False, 4)
        hdr.pack_start(top_row, False, False, 0)

        sub_row = Gtk.Box()
        self.sub_lbl = Gtk.Label(label="Loading tunnels…")
        self.sub_lbl.get_style_context().add_class("wg-subtitle")
        self.sub_lbl.set_xalign(0)
        sub_row.pack_start(self.sub_lbl, False, False, 26)
        hdr.pack_start(sub_row, False, False, 0)
        root.pack_start(hdr, False, False, 0)

        # ── tunnel list ──
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_max_content_height(500)
        scroll.set_propagate_natural_height(True)
        self.vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.vbox.set_margin_top(12)
        self.vbox.set_margin_bottom(4)
        scroll.add(self.vbox)
        root.pack_start(scroll, True, True, 0)

        # ── details panel ──
        details_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        details_box.get_style_context().add_class("details-panel")

        dh = Gtk.Label(label="PEER DETAILS")
        dh.get_style_context().add_class("details-header")
        dh.set_xalign(0)
        details_box.pack_start(dh, False, False, 0)

        def detail_row(key):
            row = Gtk.Box(spacing=10)
            row.get_style_context().add_class("details-row")
            k = Gtk.Label(label=key)
            k.get_style_context().add_class("details-key")
            k.set_width_chars(14)
            k.set_xalign(1)
            v = Gtk.Label(label="—")
            v.get_style_context().add_class("details-val")
            v.set_xalign(0)
            v.set_ellipsize(Pango.EllipsizeMode.END)
            row.pack_start(k, False, False, 0)
            row.pack_start(v, True,  True,  0)
            details_box.pack_start(row, False, False, 0)
            return v

        self.d_endpoint  = detail_row("Endpoint:")
        self.d_handshake = detail_row("Latest handshake:")
        self.d_transfer  = detail_row("Transfer:")
        self.details_box = details_box
        root.pack_start(details_box, False, False, 0)

        # ── status bar ──
        self.statusbar = Gtk.Label(label="")
        self.statusbar.get_style_context().add_class("statusbar")
        self.statusbar.set_xalign(0)
        self.statusbar.set_ellipsize(Pango.EllipsizeMode.END)
        root.pack_start(self.statusbar, False, False, 0)

        self._rebuild_cards()
        self.refresh()
        GLib.timeout_add(REFRESH_INTERVAL, self._auto_refresh)
        self.show_all()

    # ── card builder ──────────────────────────────────────────────────────────

    def _rebuild_cards(self):
        for child in self.vbox.get_children():
            self.vbox.remove(child)
        self.tunnel_rows.clear()

        configs = get_configs()
        if not configs:
            lbl = Gtk.Label(label='No tunnels yet. Click "+" to add one.')
            lbl.get_style_context().add_class("empty-label")
            lbl.set_margin_top(32); lbl.set_margin_bottom(32)
            self.vbox.pack_start(lbl, False, False, 0)
            self.vbox.show_all()
            return

        for name in configs:
            card = Gtk.EventBox()
            card.get_style_context().add_class("tunnel-card")

            outer = Gtk.Box(spacing=12)
            outer.set_valign(Gtk.Align.CENTER)

            info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
            name_lbl = Gtk.Label(label=name)
            name_lbl.get_style_context().add_class("tunnel-name")
            name_lbl.set_xalign(0)

            status_row = Gtk.Box(spacing=5)
            dot_lbl = Gtk.Label(label="●")
            dot_lbl.get_style_context().add_class("status-dot-off")
            st_lbl  = Gtk.Label(label="Disconnected")
            st_lbl.get_style_context().add_class("status-text-off")
            st_lbl.set_xalign(0)
            status_row.pack_start(dot_lbl, False, False, 0)
            status_row.pack_start(st_lbl,  False, False, 0)

            xfer_lbl = Gtk.Label(label="")
            xfer_lbl.get_style_context().add_class("transfer-label")
            xfer_lbl.set_xalign(0)

            info.pack_start(name_lbl,   False, False, 0)
            info.pack_start(status_row, False, False, 0)
            info.pack_start(xfer_lbl,   False, False, 0)

            right = Gtk.Box(spacing=4)
            right.set_valign(Gtk.Align.CENTER)

            edit_btn = Gtk.Button()
            edit_btn.get_style_context().add_class("icon-btn")
            edit_btn.add(Gtk.Image.new_from_icon_name(
                "document-edit-symbolic", Gtk.IconSize.SMALL_TOOLBAR))
            edit_btn.set_tooltip_text("Edit config")
            edit_btn.connect("clicked", self._on_edit, name)

            spinner = Gtk.Spinner()
            spinner.set_size_request(18, 18)
            sw = Gtk.Switch()
            sw.set_valign(Gtk.Align.CENTER)
            switch_handler = sw.connect("notify::active", self._on_switch, name)

            right.pack_start(edit_btn, False, False, 0)
            right.pack_start(spinner,  False, False, 4)
            right.pack_start(sw,       False, False, 0)

            outer.pack_start(info,  True,  True,  0)
            outer.pack_start(right, False, False, 0)
            card.add(outer)
            self.vbox.pack_start(card, False, False, 0)

            self.tunnel_rows[name] = {
                "card": card, "switch": sw, "spinner": spinner,
                "dot": dot_lbl, "status_lbl": st_lbl, "xfer_lbl": xfer_lbl,
                "switch_handler": switch_handler,
            }
        self.vbox.show_all()

    # ── refresh ───────────────────────────────────────────────────────────────

    def refresh(self):
        # Never run sudo/wg on GTK's main thread. A slow privilege check used
        # to stall the UI and could make a successful toggle look disconnected.
        if self._refresh_running:
            self._refresh_pending = True
            return True
        self._refresh_running = True

        def _fetch():
            snapshot, error = get_wg_snapshot()
            GLib.idle_add(self._apply_refresh, snapshot, error)
        threading.Thread(target=_fetch, daemon=True).start()
        return True

    def _apply_refresh(self, snapshot, error):
        self._refresh_running = False
        if snapshot is None:
            # Preserve the last known state on a transient sudo/wg failure.
            # Treating an error as "no active tunnels" caused the switch to
            # flip back off even when wg-quick had succeeded.
            self.sub_lbl.set_text("Status unavailable — check WireGuard permissions")
            self.sub_lbl.set_tooltip_text(error or "Could not read WireGuard status.")
            if self._refresh_pending:
                self._refresh_pending = False
                GLib.idle_add(self.refresh)
            return False

        self.sub_lbl.set_tooltip_text(None)
        self.active = set(snapshot)
        n_up  = len(self.active)
        total = len(self.tunnel_rows)

        ctx = self.badge_lbl.get_style_context()
        ctx.remove_class("badge"); ctx.remove_class("badge-zero")
        ctx.add_class("badge" if n_up > 0 else "badge-zero")
        self.badge_lbl.set_text(str(n_up))

        if total == 0:
            self.sub_lbl.set_text("No tunnels configured")
        elif n_up == 0:
            self.sub_lbl.set_text(f"{total} tunnel{'s' if total != 1 else ''} configured")
        else:
            self.sub_lbl.set_text(f"{n_up} of {total} connected")

        for name, w in self.tunnel_rows.items():
            if name in self.busy:
                continue
            up = name in self.active
            w["switch"].handler_block(w["switch_handler"])
            try:
                w["switch"].set_active(up)
            finally:
                w["switch"].handler_unblock(w["switch_handler"])

            dot = w["dot"]; sl = w["status_lbl"]; xl = w["xfer_lbl"]
            for c in ("status-dot-on","status-dot-off"): dot.get_style_context().remove_class(c)
            for c in ("status-text-on","status-text-off"): sl.get_style_context().remove_class(c)

            if up:
                dot.get_style_context().add_class("status-dot-on")
                sl.get_style_context().add_class("status-text-on")
                sl.set_text("Connected")
                details = snapshot.get(name)
                xl.set_text(
                    f"↓ {details['rx']}  ↑ {details['tx']}" if details else ""
                )
            else:
                dot.get_style_context().add_class("status-dot-off")
                sl.get_style_context().add_class("status-text-off")
                sl.set_text("Disconnected")
                xl.set_text("")

        # The same snapshot contains details and counters, so no second sudo
        # process or locale-dependent parsing is needed.
        if self.active:
            tname = sorted(self.active)[0]
            details = snapshot.get(tname)
            if details:
                self.d_endpoint.set_text(details["endpoint"])
                self.d_handshake.set_text(details["handshake"])
                self.d_transfer.set_text(
                    f"{details['rx']} received, {details['tx']} sent"
                )
            else:
                self.d_endpoint.set_text("—")
                self.d_handshake.set_text("—")
                self.d_transfer.set_text("—")
        else:
            self.d_endpoint.set_text("—")
            self.d_handshake.set_text("—")
            self.d_transfer.set_text("—")

        if self._refresh_pending:
            self._refresh_pending = False
            GLib.idle_add(self.refresh)
        return False

    def _auto_refresh(self):
        self.refresh(); return True

    # ── toggle ────────────────────────────────────────────────────────────────

    def _on_switch(self, sw, _param, name):
        if name in self.busy: return
        action = "up" if sw.get_active() else "down"
        self._set_busy(name, True)
        self.statusbar.set_text(f"{'Connecting' if action=='up' else 'Disconnecting'} {name}…")
        run_wg(action, name, lambda ok, msg: self._on_done(ok, msg, name, action))

    def _on_done(self, ok, msg, name, action):
        self._set_busy(name, False)
        if ok:
            verb = "connected" if action == "up" else "disconnected"
            self.statusbar.set_markup(f'<span foreground="#34d399">✓  {name} {verb}</span>')
            self.refresh()
            # A second short-delay refresh covers interfaces that take a
            # moment to expose their first peer counters after wg-quick exits.
            GLib.timeout_add(750, self._refresh_once)
        else:
            self.refresh()
            self.statusbar.set_markup(f'<span foreground="#f87171">✗  Failed to bring {name} {action}</span>')
            dlg = Gtk.MessageDialog(transient_for=self, modal=True,
                message_type=Gtk.MessageType.ERROR, buttons=Gtk.ButtonsType.CLOSE,
                text=f"Failed to bring {name} {action}")
            dlg.format_secondary_text(msg or "Unknown error.")
            dlg.run(); dlg.destroy()

    def _refresh_once(self):
        self.refresh()
        return False

    def _set_busy(self, name, busy):
        w = self.tunnel_rows.get(name)
        if not w: return
        if busy:
            self.busy.add(name); w["spinner"].start(); w["switch"].set_sensitive(False)
        else:
            self.busy.discard(name); w["spinner"].stop(); w["switch"].set_sensitive(True)

    # ── editor ────────────────────────────────────────────────────────────────

    def _open_editor(self, name=None):
        dlg = ConfigEditor(self, name)
        resp = dlg.run()
        dlg.destroy()
        if resp in (Gtk.ResponseType.OK, Gtk.ResponseType.REJECT):
            # config was saved or deleted — rebuild
            self._rebuild_cards()
            self.refresh()
            if resp == Gtk.ResponseType.OK:
                n = name or "Tunnel"
                self.statusbar.set_markup(
                    f'<span foreground="#34d399">✓  {n} config saved</span>')
            else:
                self.statusbar.set_markup(
                    f'<span foreground="#f87171">  {name} deleted</span>')

    def _on_add(self, _):
        self._open_editor(name=None)

    def _on_edit(self, _, name):
        self._open_editor(name=name)


# ── system tray ───────────────────────────────────────────────────────────────

def build_tray(win):
    if not HAS_INDICATOR: return
    ind = AppIndicator.Indicator.new(
        "wg-gui", "network-vpn",
        AppIndicator.IndicatorCategory.APPLICATION_STATUS
    )
    ind.set_status(AppIndicator.IndicatorStatus.ACTIVE)
    menu = Gtk.Menu()
    show_item = Gtk.MenuItem(label="Show / Hide")
    show_item.connect("activate", lambda _: (win.hide() if win.is_visible() else win.show_all()))
    quit_item = Gtk.MenuItem(label="Quit")
    quit_item.connect("activate", lambda _: Gtk.main_quit())
    menu.append(show_item); menu.append(Gtk.SeparatorMenuItem()); menu.append(quit_item)
    menu.show_all(); ind.set_menu(menu)

    def upd():
        ind.set_icon("network-vpn" if win.active else "network-offline")
        return True
    GLib.timeout_add(5000, upd); upd()

# ── entry ─────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    app = WireGuardApp()
    build_tray(app)
    Gtk.main()
