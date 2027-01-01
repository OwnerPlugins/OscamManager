# -*- coding: utf-8 -*-
# Everything that changes files: readers, users, oscam.conf, services, raw files,
# templates, import of keys, servers and plugin settings.

import os

from Components.config import ConfigInteger, ConfigPassword, ConfigText, ConfigYesNo, NoSave, configfile
from Screens.MessageBox import MessageBox

from .__init__ import _
from . import importer, privacy
from .settings import AUTODETECTED, serverTitle, CONFIRM, EXTMENU, FOLDER, LASTSERVER, REFRESH, SIDE, HIDENAMES, UPDATES, USEPICONS, XOFFSET, oscamServer, readCFG, writeCFG
from .oscamapi import FILES, FORCED, foundDir, instances, OscamClient, OscamError, silent, startCommand, usualDirs, ways, webifProblem
from .oscamconf import ConfFile
from .schema import ACCOUNT, CONF, READER
from .ui import DESIGNW, MUTED, OK, PLUGINPATH, ROWLINE, S, SELECTED, TEXT, WARN, WHITE, Base, Form, Panel, RowList, bandSkin, element, elementValue, errorText

SERVICE = [("Service group", [
    ("disabled", "Disabled", "bool", "0", None, "", 0),
    ("caid", "CAID", "text", "", None, "", 0),
    ("provid", "Provider", "text", "", None, "", 0),
    ("srvid", "Service ID", "text", "", None, "", 0),
])]
# names used in schema.py and in the shipped templates, listed here for
# the translation
NAMES = (
    _("Main settings"),
    _("Keys and pairing"),
    _("Card reader"),
    _("Card system"),
    _("Network"),
    _("Limits"),
    _("Advanced"),
    _("Anti-cascading"),
    _("Service group"),
    _("Internal card slot 1"),
    _("Internal card slot 2"),
    _("Smargo USB reader"),
    _("Mouse USB reader"),
    _("This receiver (DVB-API)"),
    _("Card reader of the receiver, first slot"),
    _("Card reader of the receiver, second slot"),
    _("Serial USB reader, change the device if needed"),
    _("Phoenix / mouse reader on a USB serial adapter"),
    _("dvbapi section and its local user"),
    _("Tivusat card"),
    _("Own card in slot 1. Keys are not included"))
SHIPPED = PLUGINPATH + "templates"
FILELIMIT = 8 * 1024 * 1024


def edit(client, filename, change):
    """reads the file again, changes it and saves it, so nothing written meanwhile is lost"""
    text, encoding, unused, writable = client.readFile(filename)
    if not writable:
        raise OscamError("readonly")
    conf = ConfFile(text)
    change(conf)
    how = client.writeFile(filename, conf.dump(), encoding)
    activate(client, filename, how)
    return how


def activate(client, filename, how):
    if how == "offline":
        return
    if filename == "oscam.server":
        client.command("readerlist", [("action", "reloadreaders")])
    elif filename == "oscam.user" and how == "direct":
        client.command("userstats", [("action", "reinit")])


def restartNeeded(screen, done):
    """OSCam reads some files only when it starts"""
    def answered(answer):
        if answer:
            screen.background(
                lambda: screen.client.shutdown("restart"),
                lambda unused: done())
        else:
            done()
    screen.session.openWithCallback(
        answered,
        MessageBox,
        _("Saved. The changes become active when OSCam restarts.\nRestart it now?"),
        MessageBox.TYPE_YESNO,
        default=False)


def reviveOscam(screen, client, entry, done):
    """an OSCam that runs without web interface: says why, corrects, starts it again"""
    folder, pid = entry["folder"], entry["pid"]
    problem = webifProblem(folder)

    def go(password=None):
        screen.toastTimer.stop()
        screen.setHint(_("OSCam is starting..."))
        screen.background(lambda: client().revive(pid, folder, password), done)

    def typed(text):
        if text.strip():
            go(text.strip())

    if problem == "build":
        screen.session.open(MessageBox, _(
            "This OSCam was built without web interface: the plugin needs another version of it.\n%s") % folder, MessageBox.TYPE_INFO)
    elif problem == "login":
        screen.choose(_("The web interface stays closed: in oscam.conf there is only one of httpuser and httppwd. What do you do?"), [
            (_("Write a password"), lambda: screen.keyboard(_("Password of the web interface"), "", typed)),
            (_("No user and no password"), go),
            (_("Nothing"), None)])
    elif problem == "port":
        screen.ask(_("The web interface is off: httpport is missing in\n%s/oscam.conf\n\nSet port 8888 and start OSCam again?") % folder, go, always=True)
    else:
        screen.ask(_("OSCam is already running, but without web interface. It happens when its port was taken while it was starting, for example by another OSCam.\n\n%s\n\nStart it again?") % (
            "%s (PID %d): %s" % (folder, pid, ", ".join(str(x) for x in entry["ports"]) or "-")), go, always=True)


class FieldsForm(Form):
    """edits one section of an OSCam file"""

    def __init__(
            self,
            session,
            client,
            filename,
            section,
            title,
            groups,
            option=None,
            name=None,
            template=None):
        self.filename = filename
        self.section = section
        self.groups = groups
        self.option = option  # what identifies the section: label or user
        self.name = name
        self.group = 0
        self.elements = {}  # option -> (field, element, value in the file)
        self.stored = {}
        self.reset = set()
        self.overlay = {}
        self.saving = False
        if template:
            source = template.conf.section(section)
            self.overlay = dict(
                (k, v) for k, v in source.options() if v and (
                    name is None or k != option))
        Form.__init__(self, session, client, title, _(groups[0][0]))
        self.setHint(_("Reading %s...") % filename)

    def start(self):
        self.setKeys((_("Cancel"), self.keyExit))
        self.background(
            lambda: self.client.readFile(
                self.filename), self.loaded)

    def find(self, conf):
        if self.option:
            return conf.named(
                self.section,
                self.option,
                self.name) if self.name is not None else None
        return conf.section(self.section)

    def loaded(self, data):
        if not data[3]:
            self.error(OscamError("readonly"))
        conf = ConfFile(data[0])
        section = self.find(conf)
        if section is None and self.name is not None:
            self.error(OscamError("changed"))
            return
        if section is not None:
            self.stored = dict(section.options())
        self.names = [
            s.get(
                self.option) for s in conf.all(
                self.section)] if self.option else []
        self.setKeys(
            (_("Cancel"),
             self.keyExit),
            (_("Save"),
             self.save),
            (_("Section"),
             self.pickGroup) if len(
                self.groups) > 1 else None,
            (_("Default"),
             self.toDefault))
        self.display()

    def display(self):
        title, fields = self.groups[self.group]
        rows = []
        for f in fields:
            option, text, kind, default, choices, unit, size = f
            if option not in self.elements:
                current = self.stored.get(option, default)
                item = element(
                    kind, self.overlay.get(option, current), choices)
                if option not in self.overlay:
                    # as the field shows it: "0100" and "100" are not a change
                    current = elementValue(item)
                self.elements[option] = (f, item, current)
            rows.append(
                ("%s (%s)" %
                 (_(text),
                  unit) if unit else _(text),
                    self.elements[option][1]))
        self["sub"].text = "%s   %s" % (self.filename, _(title))
        self.fields(rows)
        self.setHint(_("OK: edit   left / right: change   HELP: explanation"))

    def keyHelp(self):
        from .guide import openOption, openTopic
        index = self["config"].getCurrentIndex()
        fields = self.groups[self.group][1]
        if self.elements and 0 <= index < len(fields):
            section = self.section if self.filename != "oscam.services" else "services"
            openOption(
                self.session, section, fields[index][0], _(
                    fields[index][1]), self.filename)
        else:
            openTopic(self.session, "keys")

    def pickGroup(self):
        def pick(i):
            self.group = i
            self.display()
            self["config"].setCurrentIndex(0)
        self.choose(_("Section"), [(_(g[0]), lambda i=i: pick(i))
                    for i, g in enumerate(self.groups)])

    def toDefault(self):
        index = self["config"].getCurrentIndex()
        fields = self.groups[self.group][1]
        if not 0 <= index < len(fields):
            return
        f = fields[index]
        if f[0] == self.option:
            return
        self.reset.add(f[0])
        self.overlay.pop(f[0], None)
        self.elements[f[0]] = (f, element(
            f[2], f[3], f[4]), self.elements[f[0]][2])
        self.display()
        self["config"].setCurrentIndex(index)

    def changes(self):
        """option -> new value, None removes the line"""
        result = dict((k, v) for k, v in self.overlay.items()
                      if self.stored.get(k) != v)
        for option, (f, item, current) in self.elements.items():
            value = elementValue(item)
            if value != current:
                result[option] = value or None
                if option in self.reset and value == f[3]:
                    result[option] = None
            elif option in result:
                del result[option]
            elif option in self.reset and option in self.stored:
                result[option] = None
        return result

    def changed(self):
        return bool(self.changes())

    def check(self, changes):
        """text of the first problem, or None"""
        if self.option:
            name = changes.get(self.option, self.name)
            if not name:
                return _("Enter a name first")
            if name != self.name and name in self.names:
                return errorText(OscamError("exists", name))
        for option, value in changes.items():
            if value and option in importer.RULES:
                digits = importer.cleanHex(value)
                if not digits or not importer.RULES[option](len(digits)):
                    return _("%s: length not accepted by OSCam (%d digits)") % (
                        option, len(digits or ""))
                changes[option] = digits
        return None

    def save(self):
        changes = self.changes()
        problem = self.check(changes)
        if problem:
            self.session.open(
                MessageBox,
                problem,
                MessageBox.TYPE_ERROR,
                timeout=10)
            return
        if not changes:
            self.close()
            return

        def change(conf):
            section = self.find(conf)
            if section is None:
                if self.name is not None:
                    raise OscamError("changed")
                if self.option and conf.named(
                        self.section, self.option, changes[self.option]):
                    raise OscamError("exists", changes[self.option])
                section = conf.add(self.section)
            for option in sorted(changes, key=lambda k: k != self.option):
                if changes[option] is None:
                    section.remove(option)
                else:
                    section.set(option, changes[option])
        self.setHint(_("Saving..."))
        self.saving = True
        self.background(
            lambda: edit(
                self.client,
                self.filename,
                change),
            self.saved)

    def error(self, err):
        self.setHint(_("OK: edit   left / right: change   HELP: explanation"))
        Form.error(self, err)

    def unlocked(self):
        """changes are allowed now: what was being saved is saved"""
        if self.saving:
            self.save()
        else:
            self.setHint(
                _("OK: edit   left / right: change   HELP: explanation"))

    def saved(self, how):
        if self.filename in ("oscam.conf",
                             "oscam.services") and how != "offline":
            restartNeeded(self, self.close)
        else:
            self.close()


class ReaderForm(FieldsForm):
    def __init__(self, session, client, name, template=None):
        FieldsForm.__init__(
            self,
            session,
            client,
            "oscam.server",
            "reader",
            name or _("New reader"),
            READER,
            "label",
            name,
            template)
        if name is None:
            self.overlay.setdefault(
                "label", template.name if template else "reader")
            self.overlay.setdefault("protocol", "internal")
            self.overlay.setdefault("group", "1")

    def loaded(self, data):
        if self.name is None:
            self.overlay["label"] = importer.uniqueName(
                ConfFile(data[0]), "reader", "label", self.overlay["label"])
        FieldsForm.loaded(self, data)


class AccountForm(FieldsForm):
    def __init__(self, session, client, name):
        FieldsForm.__init__(
            self,
            session,
            client,
            "oscam.user",
            "account",
            name or _("New user"),
            ACCOUNT,
            "user",
            name)
        if name is None:
            self.overlay["group"] = "1"


class ServiceForm(FieldsForm):
    def __init__(self, session, client, name):
        FieldsForm.__init__(
            self,
            session,
            client,
            "oscam.services",
            name,
            name,
            SERVICE)


class ConfigMenu(Panel):
    HELP = "config"
    ITEM = 66

    def __init__(self, session, client):
        Panel.__init__(
            self,
            session,
            client,
            _("OSCam configuration"),
            serverTitle(client))

    def load(self):
        return self.client.folder()

    def display(self, folder):
        self["sub"].text = folder or serverTitle(self.client)
        rows = [
            {
                "t": _("Templates"), "icon": "template", "ok": lambda: self.session.open(
                    Templates, self.client)}, {
                "t": _("Service groups"), "icon": "services", "ok": lambda: self.session.open(
                    Services, self.client)}, {
                        "t": _("Files"), "icon": "log", "ok": lambda: self.session.open(
                            Files, self.client)}, ]
        for i, (section, title, fields) in enumerate(CONF):
            rows.append({"t": _(title), "icon": "config", "v": _(
                "%d options") % len(fields), "ok": lambda i=i: self.section(i)})
        self.setRows(rows)

    def section(self, i):
        section, title, fields = CONF[i]
        self.session.open(FieldsForm, self.client, "oscam.conf",
                          section, _(title), [(title, fields)])

    def updateKeys(self):
        from .status import Power
        self.setKeys(
            (_("Restart"),
             lambda: self.session.open(
                Power,
                self.client)))


class Services(Panel):
    HELP = "config"

    def __init__(self, session, client):
        Panel.__init__(
            self,
            session,
            client,
            _("Service groups"),
            "oscam.services")

    def load(self):
        return ConfFile(self.client.readFile("oscam.services")[0])

    def display(self, conf):
        def count(section):
            return len(
                [x for x in (section.get("srvid") or "").split(",") if x.strip()])
        self.setRows([{"t": s.name,
                       "s": "CAID %s" % (s.get("caid") or "-"),
                       "v": str(count(s)),
                       "vs": _("services"),
                       "data": s.name,
                       "ok": lambda n=s.name: self.open(n)} for s in conf.sections if s.name])
        self.setHint("" if self["list"].list else _("No service group"))

    def updateKeys(self):
        name = self.current()
        self.setKeys(
            (_("Delete"), self.delete) if name else None, (_("Edit"), lambda: self.open(
                self.current())) if name else None, None, (_("New"), self.new))

    def open(self, name):
        self.session.openWithCallback(
            lambda *unused: self.refresh(),
            ServiceForm,
            self.client,
            name)

    def new(self):
        def typed(name):
            name = name.strip().replace("[", "").replace("]", "")
            if name:
                self.open(name)
        self.keyboard(_("Name of the group"), "", typed)

    def delete(self):
        name = self.current()

        def change(conf):
            for s in conf.all(name):
                conf.delete(s)
        self.ask(
            _("Delete the group %s?") %
            name,
            lambda: self.command(
                lambda: edit(
                    self.client,
                    "oscam.services",
                    change),
                _("%s deleted") %
                name),
            always=True)


# --- raw files -----------------------------------------------------------

class Files(Panel):
    HELP = "files"
    ITEM = 66

    def __init__(self, session, client):
        Panel.__init__(self, session, client, _("Files"), serverTitle(client))

    def load(self):
        self.client.status()
        return self.client.folder()

    def display(self, folder):
        self["sub"].text = folder or serverTitle(self.client)
        self.setRows([{"t": name,
                       "icon": "log",
                       "v": "" if writable else _("read only"),
                       "ok": lambda name=name: self.session.open(FileView,
                                                                 self.client,
                                                                 name)} for name,
                      writable in FILES])


class FileView(Base):
    """shows a file line by line; OK changes the line"""
    PAGE = 1000
    HELP = "files"

    def __init__(self, session, client, name):
        self.skin = bandSkin(True)
        self.skinName = ["OscamManagerLogFull"]
        self.name = name
        self.lines = []
        self.original = []
        self.page = 0
        self.writable = False
        self.encoding = "utf-8"
        self.searched = ""
        Base.__init__(self, session, client, name)
        self["list"] = RowList(42, DESIGNW - 88)
        self["list"].visibleRows = (1080 - 172) // 42
        self.onLayoutFinish.append(self.start)

    def start(self):
        self.setKeys()
        self.setHint(_("Reading %s...") % self.name)
        self.background(lambda: self.client.readFile(self.name), self.loaded)

    def loaded(self, data):
        text, self.encoding, exists, self.writable = data
        self.lines = text.rstrip("\n").split("\n") if text.strip() else []
        self.original = list(self.lines)
        self.display()
        if not exists:
            self.toast(_("%s does not exist yet") % self.name)

    def build(self, r, scroll):
        from Components.MultiContent import MultiContentEntryText
        from enigma import RT_HALIGN_LEFT, RT_HALIGN_RIGHT, RT_VALIGN_CENTER
        width = DESIGNW - 88 - (30 if scroll else 0)
        return [MultiContentEntryText(pos=(S(8),
                                           0),
                                      size=(S(90),
                                            S(42) - 1),
                                      font=2,
                                      flags=RT_HALIGN_RIGHT | RT_VALIGN_CENTER,
                                      text=str(r["n"] + 1),
                                      color=MUTED,
                                      color_sel=WHITE),
                MultiContentEntryText(pos=(S(120),
                                           0),
                                      size=(S(width - 130),
                                            S(42) - 1),
                                      font=3,
                                      flags=RT_HALIGN_LEFT | RT_VALIGN_CENTER,
                                      text=r["t"],
                                      color=r["c"],
                                      color_sel=WHITE),
                MultiContentEntryText(pos=(0,
                                           S(42) - 1),
                                      size=(S(DESIGNW - 88),
                                            1),
                                      font=2,
                                      text="",
                                      backcolor=ROWLINE,
                                      backcolor_sel=SELECTED)]

    def display(self, select=None):
        first = self.page * self.PAGE
        rows = []
        for i, text in enumerate(self.lines[first:first + self.PAGE]):
            stripped = text.strip()
            c = MUTED if stripped[:1] in (
                "#", ";") else OK if stripped.startswith("[") else TEXT
            rows.append(
                {"n": first + i, "t": privacy.maskLine(text.replace("\t", "    "), importer.isSecret), "c": c})
        self["list"].setRows(rows, self.build)
        if select is not None and rows:
            self["list"].moveToIndex(
                max(0, min(select - first, len(rows) - 1)))
        pages = self.pages()
        self["sub"].text = _("%d lines") % len(self.lines) + (_("   part %d of %d") % (
            self.page + 1, pages) if pages > 1 else "") + ("   *" if self.lines != self.original else "")
        if self.writable:
            self.setKeys((_("Delete line"), self.deleteLine), (_("Add line"), self.addLine), (_(
                "Import"), self.importFile), (_("Save"), self.save))
            self.setHint(_("OK: edit line   MENU: find, backups"))
        else:
            locked = self.client.readonly and (self.name, True) in FILES
            self.setKeys((_("Allow changes"), self.unlock) if locked else None)
            self.setHint(_("Read only   MENU: find"))

    def unlocked(self):
        if self.lines != self.original:
            self.store()
        else:
            self.start()

    def pages(self):
        return max(1, (len(self.lines) + self.PAGE - 1) // self.PAGE)

    def index(self):
        row = self["list"].row()
        return row["n"] if row else -1

    def keyOk(self):
        i = self.index()
        if i < 0:
            return
        if not self.writable:
            self.session.open(MessageBox, privacy.maskLine(
                self.lines[i], importer.isSecret), MessageBox.TYPE_INFO)
            return

        def typed(text):
            self.lines[i] = text
            self.display(i)
        self.keyboard(_("Line %d") % (i + 1), self.lines[i], typed)

    def deleteLine(self):
        i = self.index()
        if i >= 0:
            del self.lines[i]
            self.page = min(self.page, self.pages() - 1)
            self.display(i)

    def addLine(self):
        def typed(text):
            i = self.index() + 1
            self.lines.insert(i, text)
            self.page = i // self.PAGE
            self.display(i)
        self.keyboard(_("New line"), "", typed)

    def more(self):
        entries = [(_("Find"), self.find)]
        if self.searched:
            entries.insert(
                0, (_("Find next \"%s\"") %
                    self.searched, lambda: self.findNext(
                    self.searched)))
        if self.page + 1 < self.pages():
            entries.append((_("Next part"), lambda: self.turn(1)))
        if self.page:
            entries.append((_("Previous part"), lambda: self.turn(-1)))
        if self.writable:
            for path in self.client.backups(self.name):
                stamp = path.rsplit(".", 1)[1]
                text = "%s/%s/%s %s:%s:%s" % (stamp[6:8],
                                              stamp[4:6],
                                              stamp[:4],
                                              stamp[9:11],
                                              stamp[11:13],
                                              stamp[13:15])
                entries.append(
                    (_("Restore backup of %s") %
                     text, lambda path=path: self.replace(path)))
        return entries

    def turn(self, step):
        self.page += step
        self.display(self.page * self.PAGE)

    def find(self):
        self.keyboard(_("Find"), self.searched, self.findNext)

    def findNext(self, text):
        self.searched = text
        if not text:
            return
        start = self.index() + 1
        order = list(range(start, len(self.lines))) + list(range(0, start))
        for i in order:
            if text.lower() in self.lines[i].lower():
                self.page = i // self.PAGE
                self.display(i)
                return
        self.toast(_("Not found"))

    def importFile(self):
        def picked(path=None):
            if path:
                self.replace(path)
        self.session.openWithCallback(picked, FilePicker)

    def replace(self, path):
        try:
            text = importer.readText(path, FILELIMIT)
        except (IOError, OSError, ValueError):
            self.toast(_("This is not a text file that can be read"))
            return

        def go():
            self.lines = text.rstrip("\n").split("\n")
            self.page = 0
            self.display(0)
            self.toast(_("Loaded. Press blue to save it."))
        self.ask(
            _("Replace the content of %s with\n%s?") %
            (self.name, path), go, always=True)

    def keyExit(self):
        if self.lines != self.original:
            self.ask(
                _("Close without saving the changes?"),
                self.close,
                always=True)
        else:
            self.close()

    def save(self):
        if self.lines == self.original:
            self.toast(_("Nothing to save"))
            return
        self.ask(
            _("Save %s?\nThe previous version is kept as a backup.") %
            self.name, self.store)

    def store(self):
        text = "\n".join(self.lines) + "\n"

        def work():
            how = self.client.writeFile(self.name, text, self.encoding)
            activate(self.client, self.name, how)
            return how

        def done(how):
            self.original = list(self.lines)
            self.display(self.index())
            # these are read again by OSCam when they are saved from its web
            # interface
            live = (
                "oscam.server",
                "oscam.user",
                "oscam.srvid",
                "oscam.srvid2",
                "oscam.provid",
                "oscam.dvbapi",
                "oscam.whitelist",
                "oscam.fakecws")
            if how != "offline" and (
                    self.name not in live or how == "direct" and self.name not in live[:2]):
                restartNeeded(self, lambda: None)
            else:
                self.toast(_("Saved"))
        self.background(work, done)


class FilePicker(Panel):
    """chooses a file on the receiver; closes with its path"""
    HELP = "import"
    ITEM = 66

    def __init__(self, session):
        self.folder = None
        Panel.__init__(self, session, None, _("Choose a file"))

    def start(self):
        self["state"].text = ""
        self.updateKeys()
        self.display(self.load())

    def refresh(self):
        self.display(self.load())

    def load(self):
        if self.folder is None:
            for folder in (importer.IMPORTDIR, importer.TEMPLATEDIR):
                if not os.path.isdir(folder):
                    os.makedirs(folder, 0o755)
            mounts = [
                "/media/" +
                x for x in sorted(
                    os.listdir("/media"))] if os.path.isdir("/media") else []
            folders = [
                importer.IMPORTDIR,
                importer.TEMPLATEDIR,
                "/tmp"] + mounts + ["/"]
            return [(x, True) for x in folders if os.path.isdir(x)]
        result = []
        try:
            names = sorted(os.listdir(self.folder), key=lambda x: x.lower())
        except OSError:
            names = []
        for name in names:
            path = os.path.join(self.folder, name)
            if name.startswith("."):
                continue
            if os.path.isdir(path):
                result.append((path, True))
            elif os.path.isfile(path) and 0 < os.path.getsize(path) <= FILELIMIT:
                result.append((path, False))
        return sorted(result, key=lambda x: not x[1])

    def display(self, entries):
        rows = []
        for path, folder in entries:
            rows.append(
                {
                    "t": _("Whole receiver") if path == "/" else path if self.folder is None else os.path.basename(path),
                    "icon": "folder" if folder else "log",
                    "v": "" if folder else "%d KB" %
                    (os.path.getsize(path) //
                     1024 +
                     1),
                    "ok": (
                        lambda path=path: self.enter(path)) if folder else (
                        lambda path=path: self.close(path))})
        self["list"].rows = None
        self.setRows(rows)
        self["sub"].text = self.folder or _("Folders of the receiver")
        self.setHint("" if rows else _("This folder is empty"))

    def enter(self, path):
        self.folder = path
        self.refresh()

    def keyExit(self):
        if self.folder is None:
            self.close()
            return
        parent = os.path.dirname(self.folder)
        top = self.folder in (
            importer.IMPORTDIR,
            importer.TEMPLATEDIR,
            "/tmp", "/") or parent == "/media"
        self.folder = None if top else parent
        self.refresh()


# --- templates and keys --------------------------------------------------

class Templates(Panel):
    HELP = "templates"

    def __init__(self, session, client, kind=None, pick=False):
        self.kind = kind
        self.pick = pick
        Panel.__init__(
            self,
            session,
            client,
            _("Templates"),
            importer.TEMPLATEDIR)

    def load(self):
        return importer.templates(SHIPPED, self.kind)

    def display(self, data):
        names = {"reader": _("reader"), "account": _("user")}
        rows = []
        for t in data:
            own = t.path.startswith(importer.TEMPLATEDIR)
            rows.append(
                {
                    "t": _(
                        t.name),
                    "s": _(
                        t.description) if t.description else ", ".join(
                        names.get(
                            k,
                            "[%s]" %
                            k) for k in t.kinds()),
                    "v": _("yours") if own else "",
                    "icon": "template",
                    "data": t,
                    "ok": lambda t=t: self.use(t)})
        self.setRows(rows)
        self.setHint(_("Put your own .template files in the folder above")
                     if rows else _("No template"))

    def updateKeys(self):
        t = self.current()
        own = t and t.path.startswith(importer.TEMPLATEDIR)
        self.setKeys((_("Delete"), self.delete)
                     if own else None, (_("Import"), self.add))

    def add(self):
        def picked(path=None):
            if not path:
                return
            try:
                text = importer.readText(path)
                if not importer.Template(path, text).kinds():
                    raise ValueError("empty")
                importer.saveTemplate(
                    os.path.splitext(
                        os.path.basename(path))[0], text)
            except (IOError, OSError, ValueError):
                self.toast(_("There is no template in this file"))
                return
            self.refresh()
        self.session.openWithCallback(picked, FilePicker)

    def delete(self):
        t = self.current()

        def go():
            os.remove(t.path)
            self.refresh()
        self.ask(_("Delete the template %s?") % t.name, go, always=True)

    def use(self, t):
        if self.pick:
            self.close(t)
            return
        kinds = t.kinds()
        self.ask(_("Apply the template %s?\nIt changes: %s") % (t.name,
                                                                ", ".join(sorted(set({"reader": "oscam.server",
                                                                                      "account": "oscam.user"}.get(k,
                                                                                                                   "oscam.conf") for k in kinds)))),
                 lambda: self.background(lambda: applyTemplate(self.client,
                                                               t),
                                         self.applied),
                 always=True)

    def applied(self, restart):
        if restart:
            restartNeeded(self, lambda: self.toast(_("Template applied")))
        else:
            self.toast(_("Template applied"))


def applyTemplate(client, template):
    """True if OSCam must restart"""
    readers = template.conf.all("reader")
    accounts = template.conf.all("account")
    others = [
        s for s in template.conf.sections if s.name and s not in readers and s not in accounts]

    def addReaders(conf):
        for source in readers:
            target = conf.add("reader")
            target.set(
                "label",
                importer.uniqueName(
                    conf,
                    "reader",
                    "label",
                    source.get("label") or template.name))
            importer.applySection(source, target, ("label",))

    def addAccounts(conf):
        for source in accounts:
            target = conf.named(
                "account",
                "user",
                source.get("user")) or conf.add("account")
            importer.applySection(source, target)

    def merge(conf):
        for source in others:
            importer.applySection(
                source, conf.section(
                    source.name.lower(), create=True))
    if readers:
        edit(client, "oscam.server", addReaders)
    if accounts:
        edit(client, "oscam.user", addAccounts)
    return bool(others) and edit(client, "oscam.conf", merge) != "offline"


def importKeys(screen, name):
    """copies long keys from a text file into a reader. The keys are never shown or logged."""
    def write(keys):
        def change(conf):
            section = conf.named("reader", "label", name)
            if section is None:
                raise OscamError("changed")
            for option, digits in keys:
                section.set(option, digits)
        screen.command(
            lambda: edit(
                screen.client,
                "oscam.server",
                change),
            _("Imported: %s") %
            ", ".join(
                k for k,
                unused in keys))

    def picked(path=None):
        if not path:
            return
        try:
            named, loose = importer.parseKeys(importer.readText(path))
        except (IOError, OSError, ValueError):
            screen.toast(_("This is not a text file that can be read"))
            return
        good = [(n, v) for n, v, valid in named if valid]
        if named:
            rows = [
                _("%s: %d bytes, OK") %
                (n, len(v) // 2) if valid else _("%s: length not accepted (%d digits), skipped") %
                (n, len(v)) for n, v, valid in named]
            text = "%s\n\n%s" % (os.path.basename(path), "\n".join(rows))
            if good:
                screen.ask(
                    text + "\n\n" + _("Copy them into the reader %s?") %
                    name, lambda: write(good), always=True)
            else:
                screen.session.open(MessageBox, text, MessageBox.TYPE_ERROR)
        elif loose:
            options = importer.fitting(loose)
            if options:
                screen.choose(_("%d bytes found. Which key is it?") % (
                    len(loose) // 2), [(o, lambda o=o: write([(o, loose)])) for o in options])
            else:
                screen.session.open(
                    MessageBox,
                    _("The file has %d hexadecimal digits: OSCam has no key of this length.") %
                    len(loose),
                    MessageBox.TYPE_ERROR)
        else:
            screen.toast(_("No key found in this file"))
    screen.session.openWithCallback(picked, FilePicker)


# --- servers and settings ------------------------------------------------

class Servers(Panel):
    """closes with the server to use"""
    HELP = "start"

    def __init__(self, session, client):
        Panel.__init__(self, session, client, _("Servers"),
                       _("OK selects the server in use"))

    def start(self):
        self.display(readCFG())
        self.updateKeys()

    def refresh(self):
        self["list"].rows = None
        self.start()

    def display(self, servers):
        self.servers = servers
        rows = []
        for i, s in enumerate(servers):
            rows.append(
                {
                    "t": _("This receiver (automatic)") if s.serverName == AUTODETECTED else s.serverName,
                    "s": "%s:%s%s" %
                    (s.serverIP,
                     s.serverPort,
                     "  SSL" if s.useSSL else "") + (
                        "   " + s.folder.rsplit("/", 1)[1] if s.folder else ""),
                    "v": _("in use") if i == LASTSERVER.value and not (
                        s.serverName == AUTODETECTED and FOLDER.value) else "",
                    "vc": OK,
                    "icon": "servers",
                    "data": i,
                    "ok": lambda i=i: self.use(i)})
        self.setRows(rows + self.localRows())

    def localRows(self):
        """every OSCam of this receiver, also the ones that are not running"""
        running = {}
        active = []
        for x in instances():
            if x["folder"] not in running:
                running[x["folder"]] = x
                active.append(x["folder"])
        folders = active + [x for x in usualDirs() if x not in active]
        if len(folders) < 2:
            return []
        rows = []
        for folder in folders:
            entry = running.get(folder)
            on = bool(entry and entry["web"])
            chosen = on and FOLDER.value == folder and LASTSERVER.value == len(
                self.servers) - 1
            rows.append({"t": "OSCam  " + (folder.rsplit("/", 1)[1] or "/"),
                         "s": folder,
                         "v": _("in use") if chosen else _("running") if on else _(
                             "no web interface") if entry else _("stopped"),
                         "vs": "PID %d" % entry["pid"] if entry else "",
                         "vc": OK if on else WARN if entry else MUTED,
                         "icon": "servers",
                         "ok": lambda folder=folder, on=on, entry=entry: self.useFolder(folder, on, entry)})
        return rows

    def useFolder(self, folder, on, entry):
        if entry and not on and silent():
            def done(unused):
                self.keepFolder(folder)
                self.useAutomatic()

            reviveOscam(self, lambda: OscamClient(readCFG()[-1]), entry, done)
            return
        if entry and not on:
            self.session.open(
                MessageBox,
                _("This OSCam is running (PID %d) but its web interface does not answer on port %d (it listens on: %s).\nAnother OSCam may already use that port: stop one of the two, or give them different httpport values.") %
                (entry["pid"], entry["port"], ", ".join(str(x) for x in entry["ports"]) or "-"),
                MessageBox.TYPE_INFO)
            return
        if not on:
            self.startFolder(folder)
            return
        self.keepFolder(folder)
        self.useAutomatic()

    def useAutomatic(self):
        LASTSERVER.value = len(self.servers) - 1
        LASTSERVER.save()
        self.close(readCFG()[-1])

    def startFolder(self, folder):
        known = startCommand(folder, False)
        found = [] if known else ways(folder, True)
        if not known and not found:
            self.error(OscamError("nocommand"))
            return
        if any(True for x in instances()):
            self.session.open(
                MessageBox,
                _("Another OSCam is running. Stop it first: two of them would use the same card."),
                MessageBox.TYPE_INFO)
            return
        before = FOLDER.value

        def work(command):
            FORCED[0] = folder
            server = readCFG()[-1]
            try:
                OscamClient(server).start(folder, command)
            except Exception:
                FORCED[0] = before
                raise
            return server

        def done(server):
            self.keepFolder(folder)
            LASTSERVER.value = len(self.servers) - 1
            LASTSERVER.save()
            self.close(server)

        def go(command=known):
            self.setHint(_("OSCam is starting..."))
            self.background(lambda: work(command), done)
        if found:
            self.choose(_("How is OSCam started?"), [(text, lambda x=x: go(x)) for text, x in found])
            return
        self.ask(_("Start the OSCam of\n%s?") % folder, go, always=True)

    def keepFolder(self, folder):
        FOLDER.value = FORCED[0] = folder
        FOLDER.save()

    def use(self, i):
        if self.servers[i].serverName == AUTODETECTED and FOLDER.value:
            self.keepFolder("")
            self.servers = readCFG()
        LASTSERVER.value = i
        LASTSERVER.save()
        self.close(self.servers[i])

    def updateKeys(self):
        i = self.current()
        own = i is not None and self.servers[i].serverName != AUTODETECTED
        self.setKeys(
            (_("Delete"),
             self.delete) if own else None,
            (_("New"),
             lambda: self.edit(None)),
            (_("Edit"),
             lambda: self.edit(
                self.current())) if own else None,
            (_("Test"),
             self.test) if i is not None else None)

    def edit(self, i):
        def closed(server=None):
            if server:
                servers = self.servers
                if i is None:
                    # the automatic one stays last
                    servers.insert(len(servers) - 1, server)
                    if LASTSERVER.value >= len(servers) - 2:
                        LASTSERVER.value += 1
                        LASTSERVER.save()
                else:
                    servers[i] = server
                writeCFG(servers)
                self.refresh()
        self.session.openWithCallback(
            closed, ServerForm, None if i is None else self.servers[i])

    def delete(self):
        i = self.current()
        if i == LASTSERVER.value:
            self.toast(_("The server in use cannot be deleted"))
            return

        def go():
            del self.servers[i]
            if i < LASTSERVER.value:
                LASTSERVER.value -= 1
                LASTSERVER.save()
            writeCFG(self.servers)
            self.refresh()
        self.ask(_("Delete this server?"), go, always=True)

    def test(self):
        client = OscamClient(self.servers[self.current()])
        self.background(
            lambda: client.status()[0],
            lambda data: self.toast(
                _("Connection OK: OSCam %s") %
                data.get(
                    "version",
                    "")))


class ServerForm(Form):
    def __init__(self, session, server):
        s = server or oscamServer()
        self.elements = [
            (_("Name"), NoSave(ConfigText(default=s.serverName, fixed_size=False, visible_width=30))),
            (_("Address"), NoSave(ConfigText(default=s.serverIP, fixed_size=False, visible_width=30))),
            (_("Port"), NoSave(ConfigInteger(default=int(s.serverPort or 0), limits=(1, 65535)))),
            (_("User (httpuser)"), NoSave(ConfigText(default=s.username, fixed_size=False, visible_width=30))),
            (_("Password (httppwd)"), NoSave(ConfigPassword(default=s.password, fixed_size=False, visible_width=30))),
            ("SSL", NoSave(ConfigYesNo(default=s.useSSL))),
        ]
        Form.__init__(self, session, None, _("Server profile"))

    def start(self):
        Form.start(self)
        self.fields(self.elements)

    def save(self):
        s = oscamServer()
        s.serverName, s.serverIP, port, s.username, s.password, s.useSSL = [
            x[1].value for x in self.elements]
        s.serverIP = s.serverIP.strip()
        s.serverPort = str(port)
        if not s.serverIP or " " in s.serverIP or " " in s.username or " " in s.password or "-" in (
                s.username, s.password):
            self.session.open(
                MessageBox,
                _("Address, user and password cannot contain spaces."),
                MessageBox.TYPE_ERROR,
                timeout=10)
            return
        if s.serverName.strip() in ("", AUTODETECTED):
            s.serverName = "OSCam"
        self.close(s)


class Settings(Form):
    def __init__(self, session):
        # the real path is shown also when it was found automatically
        self.found = foundDir() or ""
        self.folder = NoSave(
            ConfigText(
                default=FOLDER.value or self.found,
                fixed_size=False,
                visible_width=30))
        Form.__init__(
            self,
            session,
            None,
            _("Plugin settings"),
            "OscamManager")

    def start(self):
        Form.start(self)
        self.fields([
            (_("Show in the extensions menu"), EXTMENU),
            (_("Side of the panel"), SIDE),
            (_("Distance from the edge"), XOFFSET),
            (_("Refresh"), REFRESH),
            (_("Ask before commands"), CONFIRM),
            (_("Show picons"), USEPICONS),
            (_("Look for updates when it opens"), UPDATES),
            (_("Hide names and addresses"), HIDENAMES),
            (_("OSCam folder (chosen by you)") if FOLDER.value else _("OSCam folder (automatic)"), self.folder),
        ])

    def save(self):
        folder = self.folder.value.strip().rstrip("/")
        if folder == self.found:
            folder = ""  # still automatic: it follows OSCam if it moves
        if folder and not os.path.isfile(os.path.join(folder, "oscam.conf")):
            self.session.open(
                MessageBox, _("There is no oscam.conf in %s") %
                folder, MessageBox.TYPE_ERROR, timeout=10)
            return
        FOLDER.value = FORCED[0] = folder
        for x in self["config"].list:
            x[1].save()
        privacy.ON[0] = HIDENAMES.value
        FOLDER.save()
        configfile.save()
        self.close(True)

    def keyExit(self):
        for x in self["config"].list:
            x[1].cancel()
        self.close()
