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

from time import time

from twisted.internet import threads

from Plugins.Plugin import PluginDescriptor
from Screens.MessageBox import MessageBox
from Screens.Standby import TryQuitMainloop

from .__init__ import _
from .settings import AUTODETECTED, EXTMENU, HIDENAMES, UPDATES, activeServer, hideNames, sameServer, serverTitle
from .editors import ConfigMenu, Servers, Settings, reviveOscam
from .guide import Guide, openTopic
from .oscamapi import OscamClient, OscamError, bootConflict, configDir, num, plain, onlyAtBoot, rememberCommands, silent, startCommand, ways
from .status import Clients, Entitlements, Failban, Power, Readers, System, Users, openLog, share, shortSpan
from .ui import Panel, errorText

from . import __version__ as VERSION
from . import updater

LOOKED = [0]  # when the updates were looked for: once a day is enough


def updateError(err):
    if not isinstance(err, updater.UpdateError):
        return "%s: %s" % (err.__class__.__name__, err)
    texts = {
        "network": _("GitHub cannot be reached."),
        "certificate": _("The certificate of GitHub cannot be checked. Look at the date of the receiver, or install ca-certificates."),
        "package": _("The downloaded package is not complete. Try again later."),
        "space": _("The files cannot be written. Look at the free space."),
    }
    return "\n".join(x for x in (texts[err.code], err.detail[:120]) if x)


class OscamManager(Panel):
    KIND = "home"
    ITEM = 64
    AUTO = True

    silent = None  # the OSCam that runs without web interface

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
        if s.folder:
            self["sub"].text += "   " + (s.folder.rsplit("/", 1)[1] or "/")

    def start(self):
        self.menu({}, [])
        self.found = None  # new version, not shown yet
        Panel.start(self)
        if UPDATES.value and not 0 <= time() - LOOKED[0] < 86400:
            LOOKED[0] = time()
            self.lookForUpdates(True)

    # --- updates ---

    def lookForUpdates(self, quiet=False):
        def work():
            # an error here has nothing to do with OSCam: it is a result like the others
            try:
                return updater.check(VERSION), None
            except Exception as err:
                return None, err

        def done(result):
            found, err = result
            if err:
                print("[OscamManager] updates:", err)
                if not quiet:
                    self.message(_("Updates") + "\n" + updateError(err), MessageBox.TYPE_ERROR)
            elif found:
                self.found = found
                if self.execing or not quiet:
                    self.offerUpdate()
            elif not quiet:
                self.message(_("OscamManager %s is the latest version.") % VERSION, MessageBox.TYPE_INFO)
        if not quiet:
            self.toast(_("Looking for updates..."))
        self.outside(work, done)

    def outside(self, func, done):
        """like background, but the answer says nothing about OSCam"""
        threads.deferToThread(func).addCallback(
            lambda result: done(result) if self.alive else None).addErrback(
            lambda failure: failure.printTraceback())

    def message(self, text, kind):
        self.session.open(MessageBox, text, kind)

    def offerUpdate(self):
        version, changes = self.found
        self.found = None
        self.ask("\n".join(
            [_("OscamManager %s is available, you have %s.") % (version, VERSION)] +
            ["- " + x for x in changes] + ["", _("Update now?")]),
            lambda: self.installUpdate(version), always=True)

    def installUpdate(self, version):
        def work():
            try:
                updater.install(version)
            except Exception as err:
                return err

        def done(err):
            if err:
                print("[OscamManager] update:", err)
                self.message(_("Not updated: version %s stays.") % VERSION + "\n" + updateError(err),
                             MessageBox.TYPE_ERROR)
                return
            self.ask(_("OscamManager %s is installed. Restart the GUI now?") % version,
                     lambda: self.session.open(TryQuitMainloop, 3), always=True)
        self.toastTimer.stop()
        self.setHint(_("Installing the update..."))
        self.outside(work, done)

    def load(self):
        if self.client.server.serverName == AUTODETECTED:
            # another OSCam may have been started in the meantime
            server = activeServer()
            if not sameServer(server, self.client.server):
                self.client = OscamClient(server)
        data, clients = self.client.status()
        self.client.learnNames()
        if self.client.isLocal():
            rememberCommands()
        return data, clients, len(self.client.failban())

    def display(self, data):
        data, clients, banned = data
        self.showServer()
        self.menu(data, clients, banned)
        if self.found and self.execing:
            self.offerUpdate()
        self.setHint(_("OSCam is read only: MENU, Allow changes")
                     if self.client.readonly else _("MENU: settings, about   HELP: guide"))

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
        elif text == errorText(OscamError("offline")) and self.client.isLocal():
            text = _("OSCam is running without web interface: red starts it again") if self.silent else _(
                "OSCam does not answer: red starts it")
        Panel.setHint(self, text)

    def stateChanged(self, online):
        before = self.online, self.silent
        Panel.stateChanged(self, online)
        self.silent = silent() if not online and self.client.isLocal() else None
        if before != (self.online, self.silent):
            self.updateKeys()

    def startOscam(self, other=False):
        self.silent = silent()  # it may have been started in the meantime
        if self.silent:
            self.reviveOscam()
            return

        def done(unused):
            self.toast(_("OSCam is running"))
            self.refresh()
            self.checkBoot()

        def go(command):
            self.toastTimer.stop()
            self.setHint(_("OSCam is starting..."))
            self.background(lambda: self.client.start(command=command), done)
        folder = getattr(self.client.server, "folder", None) or configDir()
        command = startCommand(folder)
        found = [] if command and not other else ways(folder)
        if command and other:
            found.insert(0, ("OSCam   %s" % folder, command))
        if found:
            self.choose(_("How is OSCam started?"), [(text, lambda x=x: go(x)) for text, x in found])
        else:
            go(command)

    def reviveOscam(self):
        def done(unused):
            self.toast(_("OSCam is running"))
            self.refresh()
            self.checkBoot()

        reviveOscam(self, lambda: self.client, self.silent, done)

    def checkBoot(self):
        found = bootConflict()
        if not found:
            return

        def keep(image):
            try:
                onlyAtBoot(image)
            except (IOError, OSError) as err:
                self.message(str(err), MessageBox.TYPE_ERROR)
                return
            self.toast(_("From the next boot only one OSCam starts"))
        self.choose(_("Two OSCam start at boot and disturb each other. Which one do you keep?"), [
            (_("Softcam manager of the image: %s") % found[0], lambda: keep(True)),
            ("tvManager: %s" % found[1], lambda: keep(False)),
            (_("Leave both"), None)])

    def switchNames(self):
        hideNames(not HIDENAMES.value)
        self.toast(_("Names and addresses are hidden, not in the forms to edit") if HIDENAMES.value
                   else _("Names and addresses are shown"))
        self.refresh()

    def updateKeys(self):
        self.setKeys(
            (_("Restart"), self.startOscam) if self.silent else
            (_("Start"), self.startOscam) if self.online is False and self.client.isLocal() else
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
            "OscamManager", ([(_("Allow changes"), self.unlock)] if self.client.readonly else []) + (
                [(_("Choose which OSCam to start"), lambda: self.startOscam(True))]
                if self.online is False and self.client.isLocal() and not self.silent else []) + (
                [(_("Two OSCam start at boot"), self.checkBoot)] if bootConflict() else []) + [
                (_("Plugin settings"), lambda: self.session.openWithCallback(
                    closed, Settings)), (_("Guide"), lambda: self.session.open(
                        Guide, self.client)), (_("Show names and addresses") if HIDENAMES.value else _(
                            "Hide names and addresses"), self.switchNames), (_("Look for updates"), self.lookForUpdates), (_("About"), lambda: openTopic(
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
