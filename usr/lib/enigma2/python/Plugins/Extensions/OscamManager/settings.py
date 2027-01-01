# -*- coding: utf-8 -*-
# ===============================================================================
# This is free software; you can redistribute it and/or modify it under
# the terms of the GNU General Public License as published by the Free
# Software Foundation; either version 3, or (at your option) any later
# version.
# ===============================================================================
# Settings of the plugin and the list of the servers
# (/etc/enigma2/oscammanager.cfg)

import io
import os

from Components.config import ConfigInteger, ConfigSelection, ConfigSubsection, ConfigText, ConfigYesNo, config

from .__init__ import _
from . import privacy
from .oscamapi import FORCED, LIVEPORTS, configDir, decode
from .oscamconf import ConfFile

config.plugins.OscamManager = ConfigSubsection()
config.plugins.OscamManager.lastServer = ConfigInteger(default=0)
config.plugins.OscamManager.extMenu = ConfigYesNo(default=True)
config.plugins.OscamManager.xOffset = ConfigInteger(
    default=50, limits=(0, 600))
config.plugins.OscamManager.side = ConfigSelection(
    default="right", choices=[
        ("right", _("right")), ("left", _("left"))])
config.plugins.OscamManager.refresh = ConfigSelection(
    default="5", choices=[
        (x, "%s s" %
         x) for x in (
            "2", "5", "10", "30")])
config.plugins.OscamManager.confirm = ConfigYesNo(default=True)
config.plugins.OscamManager.updates = ConfigYesNo(default=True)
config.plugins.OscamManager.hideNames = ConfigYesNo(default=False)
config.plugins.OscamManager.usePicons = ConfigYesNo(default=False)
config.plugins.OscamManager.folder = ConfigText(
    default="", fixed_size=False, visible_width=30)

LASTSERVER = config.plugins.OscamManager.lastServer
EXTMENU = config.plugins.OscamManager.extMenu
XOFFSET = config.plugins.OscamManager.xOffset
SIDE = config.plugins.OscamManager.side
REFRESH = config.plugins.OscamManager.refresh
CONFIRM = config.plugins.OscamManager.confirm
USEPICONS = config.plugins.OscamManager.usePicons
HIDENAMES = config.plugins.OscamManager.hideNames
privacy.ON[0] = HIDENAMES.value
privacy.LABELS.update(user=_("User"), reader=_("Reader"), server=_("Server"))
UPDATES = config.plugins.OscamManager.updates
FOLDER = config.plugins.OscamManager.folder
FORCED[0] = FOLDER.value.strip().rstrip("/")

CFG = "/etc/enigma2/oscammanager.cfg"
# servers of the OscamStatus plugin, only read
OLDCFG = "/etc/enigma2/oscamstatus.cfg"
AUTODETECTED = "Autodetected"


class oscamServer:
    serverName = "NewServer"
    serverIP = "127.0.0.1"
    serverPort = "8081"
    username = ""
    password = ""
    useSSL = False
    folder = None  # of the automatic one


def autodetect():
    """the OSCam of this receiver, read from its own oscam.conf"""
    server = oscamServer()
    server.serverName = AUTODETECTED
    folder = server.folder = configDir()
    if folder:
        try:
            with io.open(os.path.join(folder, "oscam.conf"), "rb") as f:
                webif = ConfFile(decode(f.read())[0]).section("webif")
        except (IOError, OSError) as err:
            print("[OscamManager] error reading oscam.conf:", err)
            webif = None
            server.serverPort = str(LIVEPORTS.get(folder, server.serverPort))
        if webif:
            port = webif.get("httpport") or server.serverPort
            if folder in LIVEPORTS and str(LIVEPORTS[folder]) != port.lstrip("+"):
                port = str(LIVEPORTS[folder])  # oscam.conf says something else
            server.useSSL = port.startswith("+")
            server.serverPort = port.lstrip("+") or server.serverPort
            server.username = str(webif.get("httpuser") or "")
            server.password = str(webif.get("httppwd") or "")
    return server


def readCFG():
    """the saved servers, then the autodetected one"""
    servers = []
    source = CFG if os.path.isfile(CFG) else OLDCFG
    if os.path.isfile(source):
        try:
            with io.open(source, "r", encoding="utf-8", errors="ignore") as cfg:
                for row in cfg.read().splitlines():
                    v = row.strip().split(" ")
                    if len(v) == 6 and v[4] != AUTODETECTED:
                        s = oscamServer()
                        s.username, s.password, s.serverIP, s.serverPort, s.serverName = [
                            str("" if x == "-" else x) for x in v[:5]]
                        s.useSSL = v[5] == "1"
                        servers.append(s)
        except Exception as err:
            print("[OscamManager] error reading config file:", err)
    for s in servers:
        privacy.learn("server", s.serverName)
        privacy.learn("host", s.serverIP)
    servers.append(autodetect())
    return servers


def hideNames(on):
    HIDENAMES.value = privacy.ON[0] = on
    HIDENAMES.save()


def writeCFG(servers):
    rows = []
    for s in servers:
        if s.serverName != AUTODETECTED:
            rows.append(u"%s %s %s %s %s %d\n" % (s.username or "-",
                                                  s.password or "-",
                                                  s.serverIP,
                                                  s.serverPort,
                                                  s.serverName.replace(" ",
                                                                       "_") or "OSCam",
                                                  int(s.useSSL)))
    # written also when empty, or the servers of the old plugin would come back
    with io.open(CFG, "w", encoding="utf-8") as cfg:
        cfg.write(u"".join(rows))
    os.chmod(CFG, 0o600)


def activeServer():
    servers = readCFG()
    index = LASTSERVER.value
    return servers[index] if index < len(servers) else servers[0]


def sameServer(a, b):
    return all(getattr(a, x) == getattr(b, x) for x in (
        "serverName", "serverIP", "serverPort", "username", "password", "useSSL", "folder"))


def serverTitle(client):
    name = client.server.serverName
    return _("This receiver") if name == AUTODETECTED else name
