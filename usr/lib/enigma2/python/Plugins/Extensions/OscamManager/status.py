# -*- coding: utf-8 -*-
# Everything that shows the state of OSCam: clients, users, readers, log,
# system, failban.

import re
from datetime import datetime

from enigma import RT_HALIGN_LEFT, RT_VALIGN_CENTER

from Components.MultiContent import MultiContentEntryText
from Screens.MessageBox import MessageBox

from .__init__ import _
from .settings import USEPICONS, serverTitle
from .importer import readerTemplate, saveTemplate
from .oscamapi import OscamError, configDir, num, plain, rememberCommands, startCommand
from .oscamconf import ConfFile
from .privacy import mask, maskRow
from .picons import picon
from .ui import BAR, DESIGNW, ERR, MUTED, OFF, OK, ROWLINE, S, SELECTED, TEXT, VALUE, WARN, WHITE, Base, Panel, RowList, bandSkin

SLOW = 1000  # ms, an ECM answered later than this is shown in yellow


def span(seconds):
    seconds = max(0, int(num(seconds)))
    days, rest = divmod(seconds, 86400)
    text = "%02d:%02d:%02d" % (rest // 3600, rest % 3600 // 60, rest % 60)
    return _("%dd %s") % (days, text) if days else text


def shortSpan(seconds):
    seconds = max(0, int(num(seconds)))
    if seconds >= 86400:
        return _("%dd %dh") % (seconds // 86400, seconds % 86400 // 3600)
    return "%dh %02dm" % (seconds // 3600, seconds % 3600 // 60)


def percent(ok, *others):
    total = ok + sum(others)
    return "%.1f%%" % (100.0 * ok / total) if total else "-"


def share(value):
    """OSCam sends the percentages without the sign"""
    return "%.1f%%" % num(value)


def isUser(client):
    return client.get("type") in ("c", "m")


def channel(client):
    request = client.get("request", {})
    name = plain(request.get("chname")) or plain(request.get("$"))
    return "" if name in ("n/a", "unknown") else name


def ident(client):
    r = client.get("request", {})
    return "%s:%s" % (r.get("caid") or "-", r.get("provid") or "-")


def fact(text, value, c=VALUE):
    return {"t": text, "v": "%s" % value, "vc": c}


def openLog(session, client, full=False, filterText=""):
    def closed(again=None):
        if again:
            openLog(session, client, *again)
    session.openWithCallback(closed, LogScreen, client, full, filterText)


class Clients(Panel):
    HELP = "problems"
    AUTO = True

    def __init__(self, session, client):
        Panel.__init__(self, session, client, _("Connected clients"))

    def load(self):
        return [c for c in self.client.status()[1] if isUser(c)]

    def display(self, data):
        rows = []
        watching = 0
        for c in data:
            name = channel(c)
            ms = num(c.get("request", {}).get("ecmtime"), -1)
            active = bool(name) and num(c.get("times", {}).get("idle")) < 60
            watching += active
            row = {
                "t": c["name"],
                "s": name or _("Idle"),
                "v": "%d ms" %
                ms if ms > 0 else "-",
                "vs": c.get(
                    "protocol",
                    ""),
                "dot": OK if active else WARN,
                "vc": WARN if ms > SLOW else VALUE,
                "data": c,
                "ok": lambda c=c: self.session.open(
                    ClientDetail,
                    self.client,
                    c)}
            if USEPICONS.value and name and picon(name):
                row.update(icon=picon(name), iconsize=(100, 60))
            rows.append(row)
        self.setRows(rows)
        self["sub"].text = _("%d connected, %d watching") % (
            len(data), watching)
        self.setHint("" if rows else _("No client is connected"))

    def updateKeys(self):
        if self.current():
            self.setKeys((_("Disconnect"), self.kill), (_("User"), self.user), (_(
                "Reader"), self.reader), (_("Log"), self.log))
        else:
            self.setKeys(None, None, None, (_("Log"), self.log))

    def log(self):
        openLog(self.session, self.client)

    def kill(self):
        killClient(self, self.current())

    def user(self):
        self.session.open(UserDetail, self.client, self.current()["name"])

    def reader(self):
        openReader(self, self.current())


def killClient(screen, c, done=None):
    if "dvbapi" in str(c.get("protocol", "")).lower():
        screen.toast(_("OSCam does not disconnect the dvbapi client"))
        return
    thread = str(c.get("thid", ""))[3:]

    def kill():
        screen.command(
            lambda: screen.client.command(
                "status", [
                    ("action", "kill"), ("threadid", thread)]), _("%s disconnected") %
            c["name"])
    screen.ask(
        _("Disconnect %s?\nThe client may connect again by itself.") %
        c["name"], kill)


def openReader(screen, c):
    name = plain(c.get("request", {}).get("answered"))
    name = re.sub(r"\s*\(.*\)$", "", name)
    if not name:
        screen.toast(_("No reader has answered yet"))
        return
    screen.session.open(ReaderDetail, screen.client, name)


class ClientDetail(Panel):
    HELP = "problems"
    KIND = "chart"
    ITEM = 56
    AUTO = True

    def __init__(self, session, client, entry):
        self.entry = entry
        Panel.__init__(
            self, session, client, entry["name"], "%s  %s" %
            (entry.get(
                "protocol", ""), entry.get(
                "connection", {}).get(
                "ip", "")))

    def load(self):
        for c in self.client.status()[1]:
            if c.get("thid") == self.entry.get("thid"):
                return c

    def display(self, c):
        if c is None:
            self.setHint(_("The client is no longer connected"))
            return
        self.entry = c
        request, times = c.get("request", {}), c.get("times", {})
        ms = num(request.get("ecmtime"), -1)
        rows = [
            fact(_("Channel"), channel(c) or _("Idle")),
            fact(_("Provider"), plain(request.get("chprovider")) or "-"),
            fact("CAID : ProvID", ident(c).replace(":", " : ")),
            fact("Service ID", request.get("srvid") or "-"),
            fact(_("Answered by"), plain(request.get("answered")) or "-"),
            fact(_("ECM time"), "%d ms" % ms if ms > 0 else "-", OK if 0 < ms <= SLOW else WARN if ms > SLOW else VALUE),
            fact("AU", {"0": _("off"), "1": _("on"), "-1": _("active")}.get(str(c.get("au")), plain(c.get("aufmt")) or "-")),
            fact(_("Online for"), span(times.get("online"))),
            fact(_("Idle for"), span(times.get("idle"))),
            fact(_("Connection"), plain(c.get("connection", {}).get("$")) or "-"),
            fact(_("Description"), plain(c.get("desc")).strip("() ") or "-"),
        ]
        self.setRows(rows)
        self.chart([int(x) for x in re.findall(
            r"\d+", str(request.get("ecmhistory") or ""))][-20:])

    def chart(self, values):
        canvas = self["canvas"]
        canvas.clear()
        canvas.fill(0, 0, S(648), S(110), 0x0f151c)
        self["l0"].text = _("Last %d ECMs") % len(
            values) if values else _("No ECM yet")
        self["v0"].text = "max %d ms" % max(values) if values else ""
        top = max(values + [1])
        for i, value in enumerate(values):
            height = max(2, int(S(106) * value / float(top)))
            canvas.fill(S(i * 32.7), S(110) - height, S(26),
                        height, WARN if value > SLOW else BAR)
        canvas.flush()

    def updateKeys(self):
        self.setKeys(
            (_("Disconnect"), lambda: killClient(
                self, self.entry)), (_("User"), lambda: self.session.open(
                    UserDetail, self.client, self.entry["name"])), (_("Reader"), lambda: openReader(
                        self, self.entry)), (_("Log"), lambda: openLog(
                            self.session, self.client, False, self.entry["name"])))


# --- users ---------------------------------------------------------------

def userState(u):
    status = plain(u["status"]).lower()
    if "disabled" in status:
        return _("Disabled"), OFF
    if "expired" in status:
        return _("Expired"), ERR
    if "online" in status:
        return "Online", OK
    if "connected" in status:
        return _("Connected, idle"), WARN
    return "Offline", OFF


def isDisabled(u):
    return "disabled" in plain(u["status"]).lower()


class Users(Panel):
    HELP = "users"
    AUTO = True

    def __init__(self, session, client):
        Panel.__init__(self, session, client, _("Users"))

    def load(self):
        return self.client.users()

    def display(self, data):
        rows = []
        online = 0
        for u in data:
            state, dot = userState(u)
            online += dot == OK
            s = u["stats"]
            ok = num(s.get("cwok")) + num(s.get("cwcache"))
            rows.append({"t": u["name"],
                         "s": state,
                         "dot": dot,
                         "v": percent(ok,
                                      num(s.get("cwnok")),
                                      num(s.get("cwtimeout"))),
                         "vs": "ECM OK",
                         "data": u,
                         "ok": lambda u=u: self.session.open(UserDetail,
                                                             self.client,
                                                             u["name"])})
        self.setRows(rows)
        self["sub"].text = _("%d users, %d online") % (len(data), online)
        self.setHint(_("MENU: other commands"))

    def updateKeys(self):
        u = self.current()
        if u:
            self.setKeys((_("Enable") if isDisabled(u) else _("Disable"), self.toggle), (_(
                "Edit"), self.edit), (_("Reset stats"), self.reset), (_("New"), self.new))
        else:
            self.setKeys(None, None, None, (_("New"), self.new))

    def more(self):
        entries = [(_("Reload users (oscam.user)"),
                    lambda: self.command(lambda: self.client.command("userstats",
                                                                     [("action",
                                                                       "reinit")]),
                                         _("Users reloaded"))),
                   (_("Reset the statistics of all users"),
                    self.resetAll)]
        if self.current():
            entries.append(
                (_("Delete %s") %
                 self.current()["name"],
                 lambda: deleteUser(
                    self,
                    self.current()["name"])))
        return entries

    def toggle(self):
        toggleUser(self, self.current())

    def reset(self):
        resetUser(self, self.current()["name"])

    def resetAll(self):
        self.ask(
            _("Reset the statistics of all users?"), lambda: self.command(
                lambda: self.client.command(
                    "userstats", [
                        ("action", "resetalluserstats")]), _("Statistics reset")))

    def edit(self):
        editUser(self, self.current()["name"])

    def new(self):
        editUser(self, None)


def toggleUser(screen, u):
    off = isDisabled(u)

    def go():
        screen.command(
            lambda: screen.client.command(
                "userstats",
                [
                    ("action",
                     "enable" if off else "disable"),
                    ("user",
                     u["name"])]),
            (_("%s enabled") if off else _("%s disabled")) %
            u["name"])
    if off:
        go()
    else:
        screen.ask(
            _("Disable the user %s?\nIt will be disconnected.") %
            u["name"], go)


def resetUser(screen, name):
    screen.ask(
        _("Reset the statistics of %s?") %
        name, lambda: screen.command(
            lambda: screen.client.command(
                "userstats", [
                    ("action", "resetstats"), ("user", name)]), _("Statistics reset")))


def withBackup(client, filename, func):
    text, unused, exists, writable = client.readFile(filename)
    if exists:
        client.backup(filename, text)
    return func()


def deleteUser(screen, name, done=None):
    def go():
        def func(): return withBackup(
            screen.client, "oscam.user", lambda: screen.client.command(
                "userstats", [
                    ("action", "delete"), ("user", name)]))
        if done:
            screen.background(func, lambda unused: done())
        else:
            screen.command(func, _("%s deleted") % name)
    screen.ask(_("Delete the user %s?") % name, go, always=True)


def editUser(screen, name):
    from .editors import AccountForm
    screen.session.openWithCallback(
        lambda *unused: screen.refresh(),
        AccountForm,
        screen.client,
        name)


class UserDetail(Panel):
    HELP = "users"
    ITEM = 56
    AUTO = True

    def __init__(self, session, client, name):
        self.name = name
        self.entry = None
        Panel.__init__(self, session, client, name)

    def load(self):
        for u in self.client.users():
            if u["name"] == self.name:
                return u

    def display(self, u):
        self.entry = u
        if u is None:
            self.setRows([])
            self.setHint(_("This user is not in oscam.user"))
            return
        s = u["stats"]
        ok, cached, nok, late = [num(s.get(k)) for k in (
            "cwok", "cwcache", "cwnok", "cwtimeout")]
        self["sub"].text = userState(u)[0]
        self.setRows([
            fact(_("Address"), u["ip"] or "-"),
            fact(_("Protocol"), plain(u["protocol"]) or "-"),
            fact("ECM OK", "%d  (%s)" % (ok, percent(ok + cached, nok, late)), OK if ok else VALUE),
            fact(_("From cache"), cached),
            fact("ECM NOK", nok),
            fact("Timeout", late, WARN if late else VALUE),
            fact(_("Ignored"), num(s.get("cwignore"))),
            fact(_("Last ECM time"), "%s ms" % num(s.get("cwlastresptime")) if num(s.get("cwlastresptime")) > 0 else "-"),
            fact("EMM OK", num(s.get("emmok"))),
            fact("EMM NOK", num(s.get("emmnok"))),
            fact(_("Seconds between ECMs"), plain(s.get("cwrate")) or "-"),
            fact(_("Time on channel"), span(s.get("timeonchannel"))),
        ])
        self.setHint(_("MENU: other commands"))

    def updateKeys(self):
        if self.entry:
            self.setKeys(
                (_("Enable") if isDisabled(
                    self.entry) else _("Disable"), lambda: toggleUser(
                    self, self.entry)), (_("Edit"), lambda: editUser(
                        self, self.name)), (_("Reset stats"), lambda: resetUser(
                            self, self.name)), (_("Log"), lambda: openLog(
                                self.session, self.client, False, self.name)))
        else:
            self.setKeys()

    def more(self):
        return [(_("Delete %s") % self.name, lambda: deleteUser(
            self, self.name, self.close))] if self.entry else []


# --- readers -------------------------------------------------------------

def readerState(r):
    if not r["on"]:
        return _("Disabled"), OFF
    if r.get("missing"):
        return _("Not loaded"), ERR
    card = r.get("card", "").upper()
    status = r["status"].lower()
    if "CARDOK" in card or card == "CONNECTED":
        return "Card OK" if "CARDOK" in card else _("Connected"), OK
    if "NEEDINIT" in card:
        return _("Needs init"), ERR
    if card in ("OFF", "UNKNOWN", "ERROR"):
        return {"OFF": _("Off"), "ERROR": _("Card error")}.get(
            card, _("Unknown")), ERR if card == "ERROR" else WARN
    if status in ("online", "active", "connected"):
        return _("Connected"), OK
    return plain(r.get("card")) or r["status"].capitalize() or _(
        "Unknown"), WARN


def loadReaders(client):
    cards = dict(
        (c["name"],
         plain(
            c.get(
                "connection",
                {}).get("$") or c.get(
                "connection",
                {}).get("status"))) for c in client.status()[1] if c.get("type") in (
                    "r",
            "p"))
    readers = client.readers()
    for r in readers:
        r["card"] = cards.get(r["name"], "")
    return addMissing(client, readers)


def addMissing(client, readers):
    """some versions of OSCam do not list the readers they did not start, for
    example the disabled ones: they are taken from oscam.server"""
    try:
        sections = ConfFile(client.readFile("oscam.server")[0]).all("reader")
    except OscamError:
        return readers
    known = dict((r["name"], r) for r in readers)
    result = []
    for s in sections:
        name = s.get("label")
        if not name:
            continue
        r = known.pop(name, None)
        if r is None:
            r = {"name": name, "status": "", "card": "", "missing": True,
                 "on": s.get("enable", "1") != "0",
                 "ip": (s.get("device") or "").split(",")[0]}
        if not r.get("protocol"):  # OSCam does not send it for a disabled reader
            r["protocol"] = s.get("protocol") or ""
        result.append(r)
    return result + [r for r in readers if r["name"] in known]


def switchReader(client, r):
    """asks OSCam; if it does not know the reader, or did not write the change,
    oscam.server is edited"""
    from .editors import edit
    value = "0" if r["on"] else "1"
    if not r.get("missing"):
        client.command("readerlist", [
            ("action", "disable" if r["on"] else "enable"), ("label", r["name"])])
    section = ConfFile(client.readFile("oscam.server")[0]).named(
        "reader", "label", r["name"])
    if section is None:
        raise OscamError("changed")
    if (section.get("enable") or "1") != value:
        def change(conf):
            conf.named("reader", "label", r["name"]).set("enable", value)
        edit(client, "oscam.server", change)


def toggleReader(screen, r):
    def go():
        screen.command(
            lambda: switchReader(screen.client, r),
            (_("%s disabled") if r["on"] else _("%s enabled")) %
            r["name"])
    if r["on"]:
        screen.ask(_("Disable the reader %s?") % r["name"], go)
    else:
        go()


def restartReader(screen, name):
    screen.ask(
        _("Restart the reader %s?") %
        name, lambda: screen.command(
            lambda: screen.client.command(
                "status", [
                    ("action", "restart"), ("label", name)]), _("%s restarted") %
            name))


def editReader(screen, name, template=None):
    from .editors import ReaderForm
    screen.session.openWithCallback(
        lambda *unused: screen.refresh(),
        ReaderForm,
        screen.client,
        name,
        template)


class Readers(Panel):
    HELP = "readers"
    AUTO = True

    def __init__(self, session, client):
        Panel.__init__(self, session, client, _("Readers and cards"))

    def load(self):
        return loadReaders(self.client)

    def display(self, data):
        rows = []
        good = 0
        for r in data:
            state, dot = readerState(r)
            good += dot == OK
            s = r.get("stats", {})
            ok = num(s.get("ecmsok"))
            rows.append({"t": r["name"],
                         "s": " ".join(x for x in (r.get("protocol",
                                                         ""),
                                                   plain(r.get("ip"))) if x),
                         "dot": dot,
                         "v": state,
                         "vs": percent(ok,
                                       num(s.get("ecmsnok")),
                                       num(s.get("ecmstout"))) + " OK" if ok else "",
                         "data": r,
                         "ok": lambda r=r: self.session.open(ReaderDetail,
                                                             self.client,
                                                             r["name"])})
        self.setRows(rows)
        self["sub"].text = _("%d ready of %d") % (good, len(data))
        self.setHint(_("MENU: other commands"))

    def updateKeys(self):
        r = self.current()
        if r:
            self.setKeys(
                (_("Disable") if r["on"] else _("Enable"), lambda: toggleReader(
                    self, self.current())), (_("Entitlements"), lambda: self.session.open(
                        Entitlements, self.client, self.current()["name"])), (_("Restart"), lambda: restartReader(
                            self, self.current()["name"])), (_("New"), self.new))
        else:
            self.setKeys(None, None, None, (_("New"), self.new))

    def new(self):
        from .editors import Templates

        def picked(template=None):
            if template:
                editReader(self, None, template)
        self.choose(
            _("New reader"), [
                (_("Empty reader"), lambda: editReader(
                    self, None)), (_("From a template"), lambda: self.session.openWithCallback(
                        picked, Templates, self.client, "reader", True))])

    def more(self):
        return [(_("Reload readers (oscam.server)"),
                 lambda: self.command(lambda: self.client.command("readerlist",
                                                                  [("action",
                                                                    "reloadreaders")]),
                                      _("Readers reloaded"))),
                (_("Reset the statistics of all readers"),
                 lambda: self.ask(_("Reset the statistics of all readers?"),
                                  lambda: self.command(lambda: self.client.page("readers.html",
                                                                                [("action",
                                                                                  "resetallrdrstats")]),
                                                       _("Statistics reset")))),
                ]


class ReaderDetail(Panel):
    HELP = "readers"
    ITEM = 56
    AUTO = True

    def __init__(self, session, client, name):
        self.name = name
        self.entry = None
        Panel.__init__(self, session, client, name)

    def load(self):
        for r in loadReaders(self.client):
            if r["name"] == self.name:
                return r

    def display(self, r):
        self.entry = r
        if r is None:
            self.setRows([])
            self.setHint(_("This reader is not in oscam.server"))
            return
        s = r.get("stats", {})
        state, dot = readerState(r)
        ok, nok, late = [num(s.get(k))
                         for k in ("ecmsok", "ecmsnok", "ecmstout")]
        self["sub"].text = " ".join(
            x for x in (
                r.get(
                    "protocol", ""), plain(
                    r.get("ip"))) if x)

        def emm(key):
            return s.get(key) or "-"
        self.setRows([
            fact(_("Status"), state, dot if dot != OFF else VALUE),
            fact("ECM OK", "%d  (%s)" % (ok, percent(ok, nok, late)), OK if ok else VALUE),
            fact("ECM NOK", nok),
            fact("Timeout", late, WARN if late else VALUE),
            fact(_("ECM filtered (header / length)"), emm("ecmsfiltered")),
            fact("EMM", _("unknown / global / shared / unique"), MUTED),
            fact(_("Written"), emm("emmwritten")),
            fact(_("Skipped"), emm("emmskipped")),
            fact(_("Blocked"), emm("emmblocked")),
            fact(_("Errors"), emm("emmerror")),
            fact(_("Loadbalancer weight"), s.get("lbweight") or "-"),
        ])
        self.setHint(_("MENU: edit, template, import keys..."))

    def updateKeys(self):
        if self.entry:
            self.setKeys(
                (_("Disable") if self.entry["on"] else _("Enable"), lambda: toggleReader(
                    self, self.entry)), (_("Entitlements"), lambda: self.session.open(
                        Entitlements, self.client, self.name)), (_("Restart"), lambda: restartReader(
                            self, self.name)), (_("Edit"), lambda: editReader(
                                self, self.name)))
        else:
            self.setKeys()

    def more(self):
        if not self.entry:
            return []
        return [(_("Statistics by channel"),
                 lambda: self.session.open(ReaderStats,
                                           self.client,
                                           self.name)),
                (_("Read the card again"),
                 lambda: self.command(lambda: self.client.command("readerlist",
                                                                  [("action",
                                                                    "reread"),
                                                                   ("label",
                                                                    self.name)]),
                                      _("Reading the card again"))),
                (_("Import keys from a file"),
                 self.importKeys),
                (_("Apply a template"),
                 self.applyTemplate),
                (_("Save as template (without keys)"),
                 self.asTemplate),
                (_("Delete reader"),
                 self.delete),
                ]

    def importKeys(self):
        from .editors import importKeys
        importKeys(self, self.name)

    def applyTemplate(self):
        from .editors import Templates

        def picked(template=None):
            if template:
                editReader(self, self.name, template)
        self.session.openWithCallback(
            picked, Templates, self.client, "reader", True)

    def asTemplate(self):
        def named(name):
            def work():
                section = ConfFile(
                    self.client.readFile("oscam.server")[0]).named(
                    "reader", "label", self.name)
                if section is None:
                    raise OscamError("changed")
                return saveTemplate(name, readerTemplate(name, section))
            if name.strip():
                self.background(
                    work, lambda path: self.toast(
                        _("Template saved")))
        self.keyboard(_("Name of the template"), self.name, named)

    def delete(self):
        def dropped(conf):
            conf.delete(conf.named("reader", "label", self.name))

        def go():
            if self.entry.get("missing"):  # OSCam cannot delete what it does not know
                from .editors import edit
                self.background(lambda: edit(self.client, "oscam.server", dropped),
                                lambda unused: self.close())
                return
            self.background(
                lambda: withBackup(
                    self.client, "oscam.server", lambda: self.client.command(
                        "readerlist", [
                            ("action", "delete"), ("label", self.name)])), lambda unused: self.close())
        self.ask(_("Delete the reader %s?") % self.name, go, always=True)


class ReaderStats(Panel):
    def __init__(self, session, client, name):
        self.name = name
        Panel.__init__(self, session, client, _("Reader statistics"), name)

    def load(self):
        return self.client.readerStats(self.name)

    def display(self, data):
        rows = []
        for e in sorted(data, key=lambda e: -e["count"]):
            good = e["rc"] == "0"
            row = {
                "t": e["channelname"] or e["srvid"],
                "s": "%s:%s:%s" %
                (e["caid"],
                 e["provid"],
                    e["srvid"]),
                "v": "%s ms" %
                e["avgtime"] if good else plain(
                    e["rcs"]),
                "vs": "%d ECM" %
                e["count"],
                "dot": OK if good else ERR,
                "data": e}
            if USEPICONS.value and picon(e["channelname"]):
                row.update(icon=picon(e["channelname"]), iconsize=(100, 60))
            rows.append(row)
        self.setRows(rows)
        self["sub"].text = _("%s, %d entries") % (self.name, len(rows))
        self.setHint("" if rows else _(
            "No statistics: the loadbalancer must be active"))

    def updateKeys(self):
        self.setKeys((_("Reset stats"), self.reset), None,
                     None, (_("Refresh"), self.refresh))

    def reset(self):
        def work():
            self.client.status()
            if self.client.readonly:
                raise OscamError("readonly")
            self.client.readerStats(self.name, "resetstat")
        self.ask(
            _("Reset the statistics of %s?") %
            self.name, lambda: self.command(
                work, _("Statistics reset")))


def cardRow(name, info, now):
    """the card itself: Tivusat cards, for example, have an end date but no packages"""
    values = dict((t.lower(), v) for t, v in info)
    m = re.match(r"(\d{4})-(\d\d)-(\d\d)", values.get("valid to", ""))
    end = datetime(int(m.group(1)), int(m.group(2)),
                   int(m.group(3)), 23, 59) if m else None
    late = end is not None and end < now
    return {"t": _("Card %s") % name,
            "s": "  ".join(x for x in (values.get("cardsystem"), values.get("rom")) if x),
            "v": end.strftime("%d/%m/%Y") if end else "",
            "vs": (_("expired") if late else _("valid")) if end else "",
            "dot": ERR if late else OK,
            "data": info}


class Entitlements(Panel):
    HELP = "problems"

    def __init__(self, session, client, name=None):
        self.name = name
        self.expired = False
        Panel.__init__(
            self,
            session,
            client,
            _("Card entitlements"),
            name or "")

    def load(self):
        names = [self.name] if self.name else [r["name"]
                                               for r in loadReaders(self.client) if readerState(r)[1] == OK]
        result = []
        cards = []
        for name in names:
            try:
                info = self.client.cardInfo(name)
            except OscamError:  # the page is only an addition
                info = []
            if info:
                cards.append((name, info))
            try:
                result += [(name, e) for e in self.client.entitlements(name)]
            except OscamError as err:
                if err.code != "api":
                    raise
                if self.name:
                    raise
        return names, result, cards

    def display(self, data):
        names, entries, cards = data
        now = datetime.now()
        found = []
        hidden = 0
        for reader, e in entries:
            end = None
            m = re.match(r"(\d{4})-(\d\d)-(\d\d)",
                         str(e.get("expireDate", "")))
            if m and int(m.group(1)) > 1971:
                end = datetime(int(m.group(1)), int(
                    m.group(2)), int(m.group(3)), 23, 59)
            days = (end - now).days if end else None
            if days is not None and days < 0:
                if not self.expired:
                    hidden += 1
                    continue
                state, dot = _("expired"), OFF
            elif days is not None and days <= 14:
                state, dot = _("expires in %d days") % days, WARN
            else:
                state, dot = _("valid"), OK
            title = plain(
                e.get("name")) or plain(
                e.get("type")) or str(
                e.get(
                    "id",
                    ""))
            found.append(
                (dot == OFF,
                 end or datetime.max,
                 {
                     "t": title,
                     "s": "%s:%s  %s" %
                     (e.get(
                         "caid",
                         ""),
                         e.get(
                         "provid",
                         ""),
                         e.get(
                         "id",
                         "") if self.name else reader),
                     "v": end.strftime("%d/%m/%Y") if end else "",
                     "vs": state,
                     "dot": dot,
                     "data": e}))
        self.setRows([cardRow(name, info, now) for name, info in cards] +
                     [x[2] for x in sorted(found, key=lambda x: x[:2])])
        self["sub"].text = self.name or ", ".join(names)
        self.setHint(
            _("%d expired entries not shown") %
            hidden if hidden else "" if found else _("The card does not list single packages")
            if cards else _("No entitlement on this card"))

    def updateKeys(self):
        self.setKeys(
            None,
            (_("Read again"),
             self.reread) if self.name else None,
            (_("Valid only") if self.expired else _("Show expired"),
             self.toggle),
            (_("Reader"),
             self.reader) if self.name else None)

    def toggle(self):
        self.expired = not self.expired
        self.refresh()

    def reread(self):
        self.command(
            lambda: self.client.command(
                "readerlist", [
                    ("action", "reread"), ("label", self.name)]), _("Reading the card again"))

    def reader(self):
        self.session.open(ReaderDetail, self.client, self.name)


# --- log -----------------------------------------------------------------

LOGLINE = re.compile(
    r"^(?:\d+[/-]\d+[/-]\d+\s+)?(\d\d:\d\d:\d\d)\s+(?:[0-9A-Fa-f]{8}\s+\S\s+)?(?:\(([^)]{1,12})\)\s*)?(.*)$")


def parseLog(text):
    m = LOGLINE.match(text)
    if not m:
        return "", "", text, TEXT
    stamp, module, message = m.group(1), (m.group(2) or "").strip(), m.group(3)
    low = message.lower()
    c = TEXT
    if re.search(r"\): (found|cache)|: found|cardok", low):
        c = OK
    elif re.search(r"timeout|not found|rejected|error|fail|invalid|needinit", low):
        c = ERR
    elif re.search(r"restart|disabled|warning|expired", low):
        c = WARN
    return stamp, module, message, c


CLEARED = {}  # address of the server -> last lines when the log was cleared


def sinceCleared(address, lines):
    """OSCam also keeps the log in memory and cannot empty it: the old lines are hidden here"""
    last = CLEARED.get(address)
    if last:
        for end in range(len(lines), 0, -1):
            if lines[max(0, end - len(last)):end] == last[-end:]:
                return lines[end:]
    return lines


class LogScreen(Base):
    HELP = "log"

    def __init__(self, session, client, full=False, filterText=""):
        self.skin = bandSkin(full)
        self.skinName = ["OscamManagerLogFull" if full else "OscamManagerLog"]
        self.full = full
        self.filterText = filterText
        self.paused = False
        self.lines = []
        Base.__init__(self, session, client, _("Live log"))
        self["list"] = RowList(42, DESIGNW - 88)
        self["list"].visibleRows = ((1080 if full else 520) - 172) // 42
        self.onLayoutFinish.append(self.refresh)
        self.onLayoutFinish.append(self.updateKeys)

    def build(self, r, scroll):
        width = DESIGNW - 88 - (30 if scroll else 0)
        flags = RT_HALIGN_LEFT | RT_VALIGN_CENTER

        def cell(x, w, text, c):
            return MultiContentEntryText(
                pos=(
                    S(x),
                    0),
                size=(
                    S(w),
                    S(42) - 1),
                font=3,
                flags=flags,
                text=text,
                color=c,
                color_sel=WHITE)
        return [
            cell(
                16,
                120,
                r["time"],
                MUTED),
            cell(
                140,
                130,
                r["module"],
                VALUE),
            cell(
                276,
                width - 286,
                r["t"],
                r["c"]),
            MultiContentEntryText(
                pos=(
                    0,
                    S(42) - 1),
                size=(
                    S(
                        DESIGNW - 88),
                    1),
                font=2,
                text="",
                backcolor=ROWLINE,
                backcolor_sel=SELECTED)]

    def tick(self):
        if self.execing and not self.paused:
            self.refresh()
        elif self.alive:
            self.refreshTimer.start(2000, True)

    def refresh(self):
        if not self.alive:
            return
        self.refreshTimer.start(2000, True)
        if self.busy:
            return

        def work():
            self.client.learnNames()
            return self.client.log()
        self.background(work, self.display, quiet=True)

    def display(self, lines):
        self.lines = lines
        wanted = self.filterText.lower()
        shown = [
            x for x in sinceCleared(
                self.client.base,
                lines) if wanted in mask(x).lower()]
        atEnd = self["list"].rows is None or self["list"].getSelectionIndex() >= len(
            self["list"].list) - 1
        rows = []
        for text in shown:
            stamp, module, message, c = parseLog(text)
            rows.append(maskRow({"time": stamp, "module": module,
                                 "t": message, "c": c, "full": text}))
        self["list"].setRows(rows, self.build)
        if atEnd and rows:
            self["list"].moveToIndex(len(rows) - 1)
        self.updateKeys()

    def updateKeys(self):
        self.setKeys(
            (_("Clear"),
             self.clearLog),
            (_("Resume") if self.paused else _("Pause"),
             self.pause),
            ("Debug",
             lambda: self.session.open(
                 Debug,
                 self.client)),
            (_("Smaller") if self.full else _("Full screen"),
             lambda: self.close(
                (not self.full,
                 self.filterText))))
        state = _("Paused") if self.paused else _("Refresh every 2 s")
        self["sub"].text = "%s   %s" % (state, _("%d lines") % len(
            self["list"].list) + (_(" with \"%s\"") % self.filterText if self.filterText else ""))
        self.setHint(_("OK: whole line   MENU: filter   HELP"))

    def pause(self):
        self.paused = not self.paused
        self.updateKeys()
        if not self.paused:
            self.refresh()

    def keyOk(self):
        row = self["list"].row()
        if row:
            self.session.open(MessageBox, row["full"], MessageBox.TYPE_INFO)

    def keyMenu(self):
        def typed(text):
            self.filterText = text.strip()
            self.display(self.lines)
        if self.filterText:
            typed("")
        else:
            self.keyboard(_("Show only the lines with"), "", typed)

    def clearLog(self):
        def work():
            lines = self.client.log()
            try:
                self.client.page(
                    "files.html", [
                        ("file", "logfile"), ("clear", "logfile")])
            except OscamError as err:
                if err.code != "readonly":  # the screen can be emptied all the same
                    raise
            return lines

        def done(lines):
            CLEARED[self.client.base] = lines[-3:]
            self["list"].rows = None
            self.display(lines)
            self.toast(_("Log cleared"))
        self.ask(_("Clear the log?"), lambda: self.background(work, done))


class Debug(Panel):
    HELP = "log"
    ITEM = 56
    LEVELS = [
        (0,
         _("No debug")),
        (1,
         _("Detailed error messages")),
        (2,
         _("ATR, ECM and CW dumps")),
        (4,
         _("Reader traffic")),
        (8,
         _("Client traffic")),
        (16,
         _("Reader device, IFD layer")),
        (32,
         _("Reader device, I/O layer")),
        (64,
         "EMM"),
        (128,
         "DVB-API"),
        (256,
         "Loadbalancer"),
        (512,
         "CacheEX"),
        (1024,
         _("Client ECM")),
        (65535,
         _("Everything"))]

    def __init__(self, session, client):
        self.level = 0
        Panel.__init__(self, session, client, _("Debug level"))

    def load(self):
        found = [re.search(r"debug_level=(\d+)", x) for x in self.client.log()]
        levels = [int(m.group(1)) for m in found if m]
        return levels[-1] if levels else self.level

    def display(self, level):
        self.level = level
        rows = []
        for value, text in self.LEVELS:
            on = level == value if value in (0, 65535) else bool(level & value)
            rows.append({"t": text, "v": _("on") if on else "",
                        "vc": OK, "ok": lambda value=value: self.toggle(value)})
        self.setRows(rows)
        self["sub"].text = _("Level %d, OK switches on or off") % level

    def toggle(self, value):
        level = value if value in (0, 65535) else self.level ^ value

        def done(unused):
            self.display(level)
        self.background(lambda: self.client.debugLevel(level), done)


# --- system and failban --------------------------------------------------

class System(Panel):
    ITEM = 56
    AUTO = True

    def __init__(self, session, client):
        Panel.__init__(self, session, client, _("System and statistics"))

    def load(self):
        data = self.client.status()[0]
        data["folder"] = self.client.folder()
        return data

    def display(self, d):
        i, t = d.get("sysinfo", {}), d.get("totals", {})

        def get(group, key):
            value = plain(group.get(key))
            return value if value else "-"

        def ecm(key, rel):
            return "%s  (%s)" % (get(t, key), share(t.get(rel)))
        rows = [
            fact(_("OSCam folder"), d.get("folder") or "-"),
            fact("CPU OSCam", get(i, "oscam_cpu_sum")),
            fact(_("Load 1 / 5 / 15 min"), " / ".join(get(i, "cpu_load_%d" % x) for x in range(3))),
            fact(_("OSCam memory"), get(i, "oscam_rsssize")),
            fact(_("Free memory"), get(i, "mem_cur_free")),
            fact(_("ECM found"), ecm("total_cwok", "rel_cwok"), OK),
            fact(_("ECM not found"), ecm("total_cwnok", "rel_cwnok")),
            fact("ECM timeout", ecm("total_cwtout", "rel_cwtout")),
            fact(_("From cache"), ecm("total_cwcache", "rel_cwcache")),
            fact(_("ECMs per minute"), get(t, "total_ecm_min")),
            fact("EMM OK / NOK", "%s / %s" % (get(t, "total_emok"), get(t, "total_emnok"))),
            fact(_("Users online"), "%s / %s" % (get(t, "total_online"), get(t, "total_users"))),
            fact(_("Active readers"), "%s / %s" % (get(t, "total_active_readers"), get(t, "total_readers"))),
        ]
        if get(t, "total_cachexgot") != "-":
            rows.append(fact(_("CacheEX push / got / hit"), " / ".join(get(t, x)
                        for x in ("total_cachexpush", "total_cachexgot", "total_cachexhit"))))
        rows += [fact(_("Processes"), get(i, "server_procs")),
                 fact(_("Started"), startTime(d)), fact("Commit", get(d, "commit"))]
        self.setRows(rows)
        self["sub"].text = "OSCam %s  uptime %s" % (
            plain(d.get("version")), shortSpan(d.get("apiruntime")))

    def updateKeys(self):
        self.setKeys((_("Restart"), lambda: self.session.open(Power, self.client)), None, (_(
            "Reset stats"), self.reset), (_("Log"), lambda: openLog(self.session, self.client)))

    def reset(self):
        def work():
            self.client.command("userstats", [("action", "resetalluserstats")])
            self.client.page("readers.html", [("action", "resetallrdrstats")])
        self.ask(_("Reset the statistics of all users and readers?"),
                 lambda: self.command(work, _("Statistics reset")))


def startTime(d):
    m = re.match(r"(\d{4})-(\d\d)-(\d\d)T(\d\d:\d\d)",
                 str(d.get("starttime", "")))
    return "%s/%s/%s %s" % (m.group(3),
                            m.group(2),
                            m.group(1),
                            m.group(4)) if m else plain(
        d.get("starttime")) or "-"


class Failban(Panel):
    AUTO = True

    def __init__(self, session, client):
        Panel.__init__(self, session, client, "Failban")

    def load(self):
        return self.client.failban()

    def display(self, data):
        self.setRows([{"t": e["address"].split("@")[0],
                       "s": _("%s attempts, user %s") % (e["count"],
                                                         e["user"] or "-"),
                       "v": span(e["left"]) if num(e["left"]) > 0 else "",
                       "vs": _("to release") if num(e["left"]) > 0 else "",
                       "dot": ERR,
                       "data": e} for e in data])
        self["sub"].text = _("%d blocked addresses") % len(data)
        self.setHint("" if data else _("No address is blocked"))

    def updateKeys(self):
        if self.current():
            self.setKeys(
                (_("Unblock"), lambda: self.free(
                    self.current()["id"])), None, (_("Unblock all"), lambda: self.ask(
                        _("Unblock all addresses?"), lambda: self.free("all"))))
        else:
            self.setKeys()

    def free(self, address):
        def work():
            self.client.status()
            if self.client.readonly:
                raise OscamError("readonly")
            self.client.failban(address)
        self.command(work, _("Address unblocked") if address !=
                     "all" else _("List emptied"))


class Power(Panel):
    def __init__(self, session, client):
        Panel.__init__(
            self,
            session,
            client,
            _("Restart and shutdown"),
            serverTitle(client))

    def load(self):
        if self.client.isLocal():
            rememberCommands()
        return True

    def canStart(self):
        return self.client.isLocal() and startCommand(
            getattr(self.client.server, "folder", None) or configDir()) is not None

    def display(self, unused):
        self.setRows(
            [
                {
                    "t": _("Restart OSCam"), "s": _("Back in a few seconds"), "ok": lambda: self.go(
                        "restart", _("Restart OSCam?\nAll clients will be disconnected."), _("OSCam is restarting"))}, {
                    "t": _("Shut down OSCam"), "s": _("Start it again from the main menu, red key") if self.canStart() else _("You cannot start it again from here"), "ok": lambda: self.go(
                        "shutdown", _("Shut down OSCam?\nAll clients will be disconnected.") if self.canStart() else _("Shut down OSCam?\nAll clients will be disconnected. To start it again use the softcam manager of the receiver."), _("OSCam is shutting down"))}, {
                            "t": _("Reload readers"), "s": _("Reads oscam.server again"), "ok": lambda: self.command(
                                lambda: self.client.command(
                                    "readerlist", [
                                        ("action", "reloadreaders")]), _("Readers reloaded"))}, {
                                            "t": _("Reload users"), "s": _("Reads oscam.user again"), "ok": lambda: self.command(
                                                lambda: self.client.command(
                                                    "userstats", [
                                                        ("action", "reinit")]), _("Users reloaded"))}, ])

    def go(self, action, question, text):
        self.ask(
            question,
            lambda: self.background(
                lambda: self.client.shutdown(action),
                lambda unused: self.toast(text)),
            always=True)

    def updateKeys(self):
        self.setKeys(
            None,
            None,
            None,
            (_("Log"),
             lambda: openLog(
                self.session,
                self.client)))
