# -*- coding: utf-8 -*-
# ===============================================================================
# OscamManager by Lululla
#
# Written from scratch on an idea of Pr2. The picon lookup and the format of the
# server list come from OscamStatus (puhvogel, Pr2, lareq).
#
# This is free software; you can redistribute it and/or modify it under
# the terms of the GNU General Public License as published by the Free
# Software Foundation; either version 3, or (at your option) any later
# version.
# ===============================================================================

from Plugins.Plugin import PluginDescriptor

from .__init__ import _
from .settings import EXTMENU, activeServer, serverTitle
from .editors import ConfigMenu, Servers, Settings
from .guide import Guide, openTopic
from .oscamapi import OscamClient, OscamError, configDir, num, plain
from .status import Clients, Entitlements, Failban, Power, Readers, System, Users, openLog, share, shortSpan
from .ui import Panel, errorText

from . import __version__ as VERSION


class OscamManager(Panel):
    KIND = "home"
    ITEM = 64
    AUTO = True

    def __init__(self, session):
        Panel.__init__(
            self,
            session,
            OscamClient(
                activeServer()),
            "OscamManager " +
            VERSION)
        self.showServer()

    def showServer(self):
        s = self.client.server
        self["sub"].text = "%s   %s:%s" % (
            serverTitle(self.client), s.serverIP, s.serverPort)

    def start(self):
        self.menu({}, [])
        Panel.start(self)

    def load(self):
        data, clients = self.client.status()
        return data, clients, len(self.client.failban())

    def display(self, data):
        data, clients, banned = data
        self.menu(data, clients, banned)
        self.setHint(_("MENU: settings, about   HELP: guide"))

    def menu(self, data, clients, banned=0):
        t, i = data.get("totals", {}), data.get("sysinfo", {})
        users = [c for c in clients if c.get("type") in ("c", "m")]
        times = [x for x in (num(c.get("request", {}).get(
            "ecmtime"), -1) for c in users) if x > 0]
        numbers = [
            (share(
                t.get("rel_cwpos")) if num(
                t.get("total_cwok")) + num(
                t.get("total_cwcache")) + num(
                    t.get("total_cwnok")) + num(
                        t.get("total_cwtout")) else "-",
                "ECM OK"),
            ("%d ms" % (sum(times) // len(times)) if times else "-",
             _("ECM time")),
            (str(
                len(users)) if data else "-",
             _("clients")),
            (shortSpan(
                data.get("apiruntime")) if data else "-",
             "uptime"),
        ]
        for n, (value, text) in enumerate(numbers):
            self["v%d" % n].text = value
            self["l%d" % n].text = text
        cpu = plain(i.get("oscam_cpu_sum"))

        def screen(cls):
            return lambda: self.session.open(cls, self.client)
        self.setRows([
            {"icon": "clients", "t": _("Connected clients"), "v": str(len(users)) if data else "", "ok": screen(Clients)},
            {"icon": "users", "t": _("Users"), "v": plain(t.get("total_users")), "ok": screen(Users)},
            {"icon": "readers", "t": _("Readers and cards"), "v": plain(t.get("total_readers")), "ok": screen(Readers)},
            {"icon": "rights", "t": _("Card entitlements"), "ok": screen(Entitlements)},
            {"icon": "log", "t": _("Live log"), "ok": lambda: openLog(self.session, self.client)},
            {"icon": "system", "t": _("System and statistics"), "v": "CPU " + cpu if cpu else "", "ok": screen(System)},
            {"icon": "failban", "t": "Failban", "v": str(banned) if banned else "", "ok": screen(Failban)},
            {"icon": "config", "t": _("OSCam configuration"), "ok": screen(ConfigMenu)},
            {"icon": "power", "t": _("Restart and shutdown"), "ok": screen(Power)},
            {"icon": "servers", "t": _("Servers"), "ok": self.servers},
            {"icon": "guide", "t": _("Guide"), "ok": screen(Guide)},
        ])

    def setHint(self, text):
        if text == errorText(
                OscamError("offline")) and self.client.isLocal() and not configDir():
            text = _("oscam.conf not found: MENU, Plugin settings")
        Panel.setHint(self, text)

    def updateKeys(self):
        self.setKeys(
            (_("Restart"), lambda: self.session.open(
                Power, self.client)), (_("Log"), lambda: openLog(
                    self.session, self.client)), (_("Readers"), lambda: self.session.open(
                        Readers, self.client)), (_("Servers"), self.servers))

    def servers(self):
        def closed(server=None):
            self.client = OscamClient(server or activeServer())
            self.showServer()
            self.refresh()
        self.session.openWithCallback(closed, Servers, self.client)

    def keyMenu(self):
        def closed(saved=None):
            if saved:  # position and side are read when the screen is built
                self.close(True)
        self.choose(
            "OscamManager", [
                (_("Plugin settings"), lambda: self.session.openWithCallback(
                    closed, Settings)), (_("Guide"), lambda: self.session.open(
                        Guide, self.client)), (_("About"), lambda: openTopic(
                            self.session, "about")), ])


def main(session, **kwargs):
    def closed(again=None):
        if again:
            main(session)
    session.openWithCallback(closed, OscamManager)


def Plugins(**kwargs):
    l = [
        PluginDescriptor(
            name="OscamManager",
            description=_("Status and control of OSCam"),
            where=PluginDescriptor.WHERE_PLUGINMENU,
            icon="OscamManager.png",
            fnc=main)]
    if EXTMENU.value:
        l.append(
            PluginDescriptor(
                name="OscamManager",
                description=_("Status and control of OSCam"),
                where=PluginDescriptor.WHERE_EXTENSIONSMENU,
                icon="OscamManager.png",
                fnc=main))
    return l
