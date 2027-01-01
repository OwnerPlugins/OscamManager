# -*- coding: utf-8 -*-
# Common parts of all screens: skin, list, colour keys, background requests.

from twisted.internet import threads

from enigma import eListboxPythonMultiContent, eTimer, getDesktop, gFont, RT_HALIGN_LEFT, RT_HALIGN_RIGHT, RT_VALIGN_CENTER, BT_SCALE, BT_KEEP_ASPECT_RATIO

from Components.ActionMap import ActionMap
from Components.ConfigList import ConfigListScreen
from Components.config import ConfigInteger, ConfigPassword, ConfigSelection, ConfigText, ConfigYesNo, NoSave, getConfigListEntry
from Components.Label import Label
from Components.MenuList import MenuList
from Components.MultiContent import MultiContentEntryPixmapAlphaBlend, MultiContentEntryText
from Components.Pixmap import Pixmap
from Components.Sources.CanvasSource import CanvasSource
from Components.Sources.StaticText import StaticText
from Screens.ChoiceBox import ChoiceBox
from Screens.MessageBox import MessageBox
from Screens.Screen import Screen
from Screens.VirtualKeyBoard import VirtualKeyBoard
from Tools.Directories import SCOPE_PLUGINS, resolveFilename
from Tools.LoadPixmap import LoadPixmap

from .__init__ import _
from .settings import CONFIRM, REFRESH, SIDE, XOFFSET
from .oscamapi import OscamError
from .privacy import mask, maskRow

PLUGINPATH = resolveFilename(SCOPE_PLUGINS, "Extensions/OscamManager/")

# One skin for every resolution: all numbers below are for 1920x1080 and
# S() scales them.
SCREENW = getDesktop(0).size().width()
SCREENH = getDesktop(0).size().height()
FACTOR = min(SCREENH / 1080.0, SCREENW / 1280.0)
DESIGNW = int(SCREENW / FACTOR)
PANELW = 720

BACK, RAISED, LINE, ROWLINE = 0x0f151c, 0x18212b, 0x2a3644, 0x1e2833
TEXT, VALUE, MUTED, WHITE, MUTEDSEL = 0xeef2f6, 0xcfd8e0, 0xa3b0bd, 0xffffff, 0xdbe8f2
SELECTED = 0x1f5f8b
OK, WARN, ERR, OFF, BAR = 0x5cc48a, 0xe3b341, 0xef7f7c, 0x6b7885, 0x6fa8cc
KEYCOLORS = (("red", 0xd9433f), ("green", 0x3f9e54),
             ("yellow", 0xd8b02c), ("blue", 0x3b78d0))

FULLSCREEN = 2


def S(n):
    return int(round(n * FACTOR))


def box(x, y, w, h):
    return 'position="%d,%d" size="%d,%d"' % (S(x), S(y), S(w), S(h))


def color(c):
    return "#%06x" % c


def label(kind, name, area, size, fg=TEXT, align="left", bg=BACK, wrap=True):
    return '<widget %s="%s" %s%s font="Regular;%d" halign="%s" valign="center" foregroundColor="%s" backgroundColor="%s" transparent="1" zPosition="2"%s/>' % (
        kind, name, ' render="Label" ' if kind == "source" else " ", area, S(size), align, color(fg), color(bg), "" if wrap else ' noWrap="1"')


def line(x, y, w, h, c):
    return '<eLabel %s backgroundColor="%s" zPosition="1"/>' % (
        box(x, y, w, h), color(c))


def keysSkin(x, y, width):
    out = []
    for i, (name, c) in enumerate(KEYCOLORS):
        out.append(label("source", "key_" + name, box(x + i *
                   (width + 16), y, width, 30), 22, wrap=False))
        out.append('<widget name="bar_%s" %s backgroundColor="%s" zPosition="2"/>' %
                   (name, box(x + i * (width + 16), y + 38, width, 6), color(c)))
    return out


def panelX():
    offset = min(int(XOFFSET.value), SCREENW - S(PANELW))
    return offset if SIDE.value == "left" else SCREENW - S(PANELW) - offset


def panelSkin(kind, itemHeight):
    """kind: list, home (four numbers on top), chart (ECM times on top), config"""
    top = {"home": 224, "chart": 304}.get(kind, 138)
    rows = (940 - top) // itemHeight
    out = [
        '<screen name="OscamManagerPanel" title="OscamManager" flags="wfNoBorder" position="%d,0" size="%d,%d" backgroundColor="%s">' %
        (panelX(), S(PANELW), SCREENH, color(BACK))]
    out.append(label("source", "title", box(36, 24, 490, 46), 36, wrap=False))
    out.append(
        label(
            "source", "sub", box(
                36, 70, 648, 32), 22, MUTED, wrap=False))
    out.append(
        label(
            "source", "state", box(
                530, 30, 154, 36), 22, MUTED, "right", wrap=False))
    out.append(line(0, 122, PANELW, 2, LINE))
    if kind == "home":
        for i in range(4):
            out.append(
                label(
                    "source", "v%d" %
                    i, box(
                        36 + i * 162, 134, 158, 44), 32, wrap=False))
            out.append(
                label(
                    "source", "l%d" %
                    i, box(
                        36 + i * 162, 178, 158, 30), 20, MUTED, wrap=False))
    if kind == "chart":
        out.append(
            label(
                "source", "l0", box(
                    36, 134, 400, 32), 22, MUTED, wrap=False))
        out.append(
            label(
                "source", "v0", box(
                    440, 134, 244, 32), 22, MUTED, "right", wrap=False))
        out.append('<widget source="canvas" render="Canvas" %s zPosition="2"/>' %
                   box(36, 172, 648, 110))
        out.append(line(36, 284, 648, 2, LINE))
    colors = 'backgroundColor="%s" foregroundColor="%s" backgroundColorSelected="%s" foregroundColorSelected="%s"' % tuple(
        color(c) for c in (BACK, TEXT, SELECTED, WHITE))
    # whole rows after the rounding, or the last one would not fit in HD
    area = 'position="%d,%d" size="%d,%d"' % (
        S(20), S(top), S(680), rows * S(itemHeight))
    if kind == "config":
        out.append(
            '<widget name="config" %s itemHeight="%d" font="Regular;%d" scrollbarMode="showOnDemand" %s zPosition="2"/>' %
            (area, S(itemHeight), S(25), colors))
        out.append(
            '<widget name="HelpWindow" %s zPosition="1" transparent="1" alphatest="on"/>' %
            box(
                60,
                640,
                2,
                2))
    else:
        out.append(
            '<widget name="list" %s scrollbarMode="showOnDemand" %s zPosition="2"/>' %
            (area, colors))
    out.append(
        label(
            "source", "hint", box(
                36, 944, 648, 36), 21, MUTED, wrap=False))
    out.append(line(0, 988, PANELW, 2, LINE))
    out += keysSkin(36, 1006, 150)
    out.append("</screen>")
    return "\n".join(out)


def bandSkin(full):
    """log: a wide band at the bottom, or the whole screen"""
    height = 1080 if full else 520
    rows = (height - 172) // 42
    out = [
        '<screen name="OscamManagerLog" title="OscamManager" flags="wfNoBorder" position="0,%d" size="%d,%d" backgroundColor="%s">' %
        (SCREENH - S(height), SCREENW, S(height), color(BACK))]
    out.append(label("source", "title", box(60, 16, 700, 46), 34, wrap=False))
    out.append(
        label(
            "source", "sub", box(
                DESIGNW - 860, 20, 800, 40), 24, MUTED, "right", wrap=False))
    out.append(line(0, 74, DESIGNW, 2, LINE))
    out.append(
        '<widget name="list" %s scrollbarMode="showOnDemand" backgroundColor="%s" foregroundColor="%s" backgroundColorSelected="%s" foregroundColorSelected="%s" zPosition="2"/>' %
        ('position="%d,%d" size="%d,%d"' %
         (S(44), S(84), S(
             DESIGNW - 88), rows * S(42)), color(BACK), color(TEXT), color(SELECTED), color(WHITE)))
    out.append(line(0, height - 82, DESIGNW, 2, LINE))
    out += keysSkin(60, height - 66, 220)
    out.append(
        label(
            "source", "hint", box(
                1020, height - 66, DESIGNW - 1080, 40), 22, MUTED, "right", wrap=False))
    out.append("</screen>")
    return "\n".join(out)


def icon(name):
    return LoadPixmap(PLUGINPATH + "icons/%s.png" % name)


class RowList(MenuList):
    def __init__(self, itemHeight, width=680):
        MenuList.__init__(self, [], True, eListboxPythonMultiContent)
        self.itemHeight = itemHeight
        self.width = width
        for i, size in enumerate((29, 26, 22, 24)):
            self.l.setFont(i, gFont("Regular", S(size)))
        self.l.setItemHeight(S(itemHeight))
        self.rows = None
        self.visibleRows = 1

    def postWidgetCreate(self, instance):
        MenuList.postWidgetCreate(self, instance)
        instance.setItemHeight(S(self.itemHeight))

    def setRows(self, rows, build):
        """redraws only when something changed, so a refresh does not flicker"""
        shown = [
            dict(
                (k, v) for k, v in r.items() if k not in (
                    "ok", "data")) for r in rows]
        if shown == self.rows and self.list:
            # same look: only the attached functions and data are new
            for old, new in zip(self.list, rows):
                old[0].clear()
                old[0].update(new)
            return
        index = self.getSelectionIndex() if self.rows else 0
        self.rows = shown
        scroll = len(rows) > self.visibleRows
        self.setList([[dict(r)] + build(r, scroll) for r in rows])
        if index and rows:
            self.moveToIndex(min(index, len(rows) - 1))

    def row(self):
        current = self.getCurrent()
        return current[0] if current else None


def textWidth(text, size):
    """rough width, only to share the row between the left and the right text"""
    return int(len(text) * size * 0.56) + 12


def buildRow(r, scroll, height, width):
    """t title, s second line, v value, vs second line of the value, icon, dot, vc value colour"""
    right = width - (36 if scroll else 16)
    x = 16
    out = []

    def text(area, font, value, c, csel, flags):
        out.append(MultiContentEntryText(pos=(S(area[0]), S(area[1])), size=(S(area[2]), S(
            area[3])), font=font, flags=flags | RT_VALIGN_CENTER, text=value, color=c, color_sel=csel))

    if r.get("dot") is not None:
        h = min(46, height - 16)
        out.append(MultiContentEntryText(pos=(S(x),
                                              S((height - h) // 2)),
                                         size=(S(10),
                                               S(h)),
                                         font=2,
                                         text="",
                                         backcolor=r["dot"],
                                         backcolor_sel=r["dot"]))
        x += 28
    if r.get("icon"):
        size = r.get("iconsize", (42, 42))
        out.append(MultiContentEntryPixmapAlphaBlend(pos=(S(x),
                                                          S((height - size[1]) // 2)),
                                                     size=(S(size[0]),
                                                           S(size[1])),
                                                     png=icon(r["icon"]) if "/" not in r["icon"] else LoadPixmap(r["icon"]),
                                                     flags=BT_SCALE | BT_KEEP_ASPECT_RATIO))
        x += size[0] + 18
    title, second, value, below = [
        r.get(k) or "" for k in (
            "t", "s", "v", "vs")]
    big = height >= 60
    space = right - x
    vw = max(
        textWidth(
            value, 26), textWidth(
            below, 22)) if value or below else 0
    vw = min(vw, max(space - textWidth(title, 29 if big else 26) - 16, space // 3))
    tw = space - vw - (12 if vw else 0)
    two = bool(second or below)
    half = (height - 72) // 2
    font = 0 if big and not two else 1
    if two:
        text((x, half, tw if value else space, 38),
             1, title, TEXT, WHITE, RT_HALIGN_LEFT)
        text((x, half + 38, space - (textWidth(below, 22) if below else 0),
             32), 2, second, MUTED, MUTEDSEL, RT_HALIGN_LEFT)
        if value:
            text((right -
                  vw, half if below else 0, vw, 38 if below else height -
                  1), 1, value, r.get("vc", VALUE), WHITE, RT_HALIGN_RIGHT)
        if below:
            text((right - vw, half + 38, vw, 32), 2,
                 below, MUTED, MUTEDSEL, RT_HALIGN_RIGHT)
    else:
        text((x, 0, tw, height - 1), font, title, TEXT, WHITE, RT_HALIGN_LEFT)
        if value:
            text((right - vw, 0, vw, height - 1), 1, value,
                 r.get("vc", VALUE), WHITE, RT_HALIGN_RIGHT)
    out.append(
        MultiContentEntryText(
            pos=(
                0,
                S(height) - 1),
            size=(
                S(width),
                1),
            font=2,
            text="",
            backcolor=ROWLINE,
            backcolor_sel=SELECTED))
    return out


class PrivateText(StaticText):
    """a text that hides names and addresses when the user wants it"""

    def __init__(self, text=""):
        StaticText.__init__(self, mask(text))

    def setText(self, text):
        StaticText.setText(self, mask(text))

    text = property(StaticText.getText, setText)


def errorText(err):
    if isinstance(err, OscamError):
        text = {
            "auth": _("User or password of the web interface not accepted"),
            "forbidden": _("OSCam refuses this address: check httpallowed"),
            "offline": _("OSCam does not answer"),
            "readonly": _("The web interface is read only (httpreadonly)"),
            "stillreadonly": _("OSCam is still read only: it does not use the file\n%s") %
            err.detail,
            "format": _("Answer not understood: OSCam may be too old"),
            "nofile": _("This OSCam does not manage the file %s") %
            err.detail,
            "toolarge": _("%s is too large to be sent: raise httpmaxrequestsize") %
            err.detail,
            "notsaved": _("%s was not saved. The previous version is in the backups.") %
            err.detail,
            "http": _("The web interface answered with error %s") %
            err.detail,
            "running": _("An OSCam is already running on this receiver, but its web interface was not found.\nIts folder and the ports on which it listens:\n%s") % err.detail,
            "nocommand": _("The plugin does not know how to start this OSCam. Start it once from the softcam manager of the receiver: then the plugin can do it too."),
            "notstarted": _("OSCam was started, but its web interface does not answer. Look at httpport in oscam.conf.") + (err.detail or ""),
            "changed": _("The entry is no longer there: open the list again"),
            "exists": _("The name %s is already in use") %
            err.detail,
        }.get(
            err.code)
        return text or _("OSCam: %s") % err.detail
    return str(err)


class Base(Screen):
    """colour keys, messages and requests in the background"""
    HELP = "start"  # topic of the guide opened by the HELP key

    def __init__(self, session, client, title, sub=""):
        Screen.__init__(self, session)
        self.client = client
        self.alive = True
        self.busy = 0
        self.unlockTried = False
        self.online = None
        self.keyFuncs = {}
        self.hint = ""
        self["title"] = PrivateText(title)
        self["sub"] = PrivateText(sub)
        self["state"] = StaticText("")
        self["hint"] = PrivateText("")
        for name, unused in KEYCOLORS:
            self["key_" + name] = StaticText("")
            self["bar_" + name] = Label("")
            self["bar_" + name].hide()
        self["actions"] = ActionMap(["OkCancelActions", "ColorActions", "MenuActions", "HelpActions"], {
            "displayHelp": self.keyHelp,
            "ok": self.keyOk,
            "cancel": self.keyExit,
            "red": lambda: self.press("red"),
            "green": lambda: self.press("green"),
            "yellow": lambda: self.press("yellow"),
            "blue": lambda: self.press("blue"),
            "menu": self.keyMenu,
        }, -1)
        self.toastTimer = eTimer()
        self.toastTimer.callback.append(self.endToast)
        self.refreshTimer = eTimer()
        self.refreshTimer.callback.append(self.tick)
        self.onClose.append(self.cleanup)

    def cleanup(self):
        self.alive = False
        self.toastTimer.stop()
        self.refreshTimer.stop()

    # --- keys ---

    def setKeys(self, *keys):
        keys = list(keys) + [None] * 4
        for (name, unused), key in zip(KEYCOLORS, keys):
            self.keyFuncs[name] = key and key[1]
            if self["key_" + name].text != (key[0] if key else ""):
                self["key_" + name].text = key[0] if key else ""
            if key:
                self["bar_" + name].show()
            else:
                self["bar_" + name].hide()

    def press(self, name):
        if self.keyFuncs.get(name):
            self.keyFuncs[name]()

    def keyOk(self):
        pass

    def keyExit(self):
        self.close()

    def keyHelp(self):
        from .guide import openTopic
        openTopic(self.session, self.HELP)

    def more(self):
        """other commands, opened with MENU: list of (text, function)"""
        return []

    def keyMenu(self):
        entries = self.more()
        if entries:
            self.choose(self["title"].text, entries)

    def choose(self, title, entries):
        def chosen(answer):
            if answer and answer[1]:
                answer[1]()
        self.session.openWithCallback(
            chosen, ChoiceBox, title=mask(title), list=[(mask(x[0]),) + tuple(x[1:]) for x in entries])

    # --- messages ---

    def setHint(self, text):
        self.hint = text
        if not self.toastTimer.isActive():
            self["hint"].text = text

    def toast(self, text):
        self["hint"].text = text
        self.toastTimer.start(3500, True)

    def endToast(self):
        self["hint"].text = self.hint

    def error(self, err):
        if isinstance(err, OscamError) and err.code == "readonly" and self.client:
            self.unlock()
            return
        self.session.open(
            MessageBox,
            mask(errorText(err)),
            MessageBox.TYPE_ERROR,
            timeout=10)

    def unlock(self):
        """OSCam refuses every change: tells why and offers to allow them"""
        path, closed = self.client.unlockState()
        if path and not closed and self.unlockTried:
            # already restarted once: asking again would never end
            self.session.open(
                MessageBox,
                errorText(OscamError("stillreadonly", path)),
                MessageBox.TYPE_ERROR)
            return
        if not path:
            self.session.open(
                MessageBox,
                _("OSCam is read only and refuses every change.\nOn that receiver set httpreadonly = 0 in the [webif] section of oscam.conf, then restart OSCam."),
                MessageBox.TYPE_ERROR)
            return
        if closed:
            text = _("OSCam is read only: httpreadonly = 1 in\n%s\n\nAllow changes? The plugin writes 0 and restarts OSCam. The channel may stop for some seconds.")
        else:
            text = _("OSCam is running read only, but this is not written in\n%s\n\nRestart OSCam, so it reads the file again?")
        self.ask(text % path, self.doUnlock, always=True)

    def doUnlock(self):
        def done(active):
            if active:
                self.toast(_("Changes are now allowed"))
                self.unlocked()
            else:
                self.session.open(
                    MessageBox,
                    _("oscam.conf is ready, but OSCam must be restarted from the softcam manager of the receiver."),
                    MessageBox.TYPE_INFO)
        self.unlockTried = True
        self.setHint(_("OSCam is restarting"))
        self.background(self.client.unlock, done)

    def unlocked(self):
        self.setHint("")
        self.refresh()

    def ask(self, text, func, always=False):
        if not always and not CONFIRM.value:
            func()
            return
        self.session.openWithCallback(
            lambda answer: answer and func(),
            MessageBox,
            mask(text),
            MessageBox.TYPE_YESNO,
            default=False)

    def keyboard(self, title, text, func):
        self.session.openWithCallback(
            lambda answer: answer is not None and func(answer),
            VirtualKeyBoard,
            title=title,
            text=text)

    # --- background ---

    def background(self, func, done=None, quiet=False):
        """func runs in a thread and must not touch the screen; done gets its result"""
        self.busy += 1

        def finished(result):
            self.busy -= 1
            if self.alive:
                self.stateChanged(True)
                if done:
                    done(result)

        def failed(failure):
            self.busy -= 1
            err = failure.value
            if not isinstance(err, OscamError):
                failure.printTraceback()
            if self.alive:
                if isinstance(err, OscamError) and err.code in ("offline", "notstarted"):
                    self.stateChanged(False)
                if quiet:
                    self.setHint(errorText(err))
                else:
                    self.error(err)

        def broken(failure):
            """an error in our own code: on the screen too, not only in the log"""
            failure.printTraceback()
            if self.alive:
                self.setHint(
                    "%s: %s" %
                    (failure.value.__class__.__name__, failure.value))

        threads.deferToThread(func).addCallbacks(
            finished, failed).addErrback(broken)

    def stateChanged(self, online):
        self.online = online
        self["state"].text = _("online") if online else _("offline")

    def refresh(self):
        pass

    def tick(self):
        self.refresh()

    def autoRefresh(self):
        self.refreshTimer.start(int(REFRESH.value) * 1000, True)


class Panel(Base):
    KIND = "list"
    ITEM = 92
    AUTO = False

    def __init__(self, session, client, title, sub=""):
        self.skin = panelSkin(self.KIND, self.ITEM)
        self.skinName = ["OscamManagerPanel_%s" % self.KIND]
        Base.__init__(self, session, client, title, sub)
        self["list"] = RowList(self.ITEM)
        self["list"].visibleRows = (
            940 - {"home": 224, "chart": 304}.get(self.KIND, 138)) // self.ITEM
        self["list"].onSelectionChanged.append(self.moved)
        if self.KIND == "home":
            for i in range(4):
                self["v%d" % i] = StaticText("")
                self["l%d" % i] = StaticText("")
        if self.KIND == "chart":
            self["l0"] = StaticText("")
            self["v0"] = StaticText("")
            self["canvas"] = CanvasSource()
        self.onLayoutFinish.append(self.start)

    def start(self):
        self.updateKeys()
        self.refresh()

    def load(self):
        """runs in a thread, returns the data"""

    def display(self, data):
        """puts the data on the screen"""

    def tick(self):
        if not self.alive:
            return
        if self.busy or not self.execing:  # still reading, or another screen is on top
            self.autoRefresh()
        else:
            self.refresh()

    def refresh(self):
        """reads now. The first call comes from onLayoutFinish, when execing is still False"""
        if not self.alive:
            return
        if not self.busy:
            if self["list"].rows is None:
                self.setHint(_("Reading..."))
            self.background(self.load, self.loaded, quiet=self.AUTO)
        if self.AUTO:
            self.autoRefresh()

    def loaded(self, data):
        if self.hint == _("Reading..."):
            self.setHint("")
        self.display(data)
        self.updateKeys()

    def setRows(self, rows):
        self["list"].setRows(
            [maskRow(r) for r in rows], lambda r, scroll: buildRow(
                r, scroll, self.ITEM, 680))

    def current(self):
        row = self["list"].row()
        return row.get("data") if row else None

    def moved(self):
        if self.alive and self["list"].instance:
            self.updateKeys()

    def updateKeys(self):
        pass

    def keyOk(self):
        row = self["list"].row()
        if row and row.get("ok"):
            row["ok"]()

    def command(self, func, text):
        """runs a command, tells the result and reads the list again"""
        def done(unused):
            self.toast(text)
            self.background(self.load, self.loaded, quiet=True)
        self.background(func, done)


class Form(Base, ConfigListScreen):
    """a list of fields; every field is (key, label, element)"""

    def __init__(self, session, client, title, sub=""):
        self.skin = panelSkin("config", 56)
        self.skinName = ["OscamManagerPanel_config"]
        Base.__init__(self, session, client, title, sub)
        self["HelpWindow"] = Pixmap()
        ConfigListScreen.__init__(self, [], session=session)
        self.onLayoutFinish.append(self.start)

    def start(self):
        self.setKeys((_("Cancel"), self.keyExit), (_("Save"), self.save))

    def fields(self, items):
        self["config"].setList([getConfigListEntry(name, element)
                               for name, element in items])

    def keyOk(self):
        current = self["config"].getCurrent()
        if not current:
            return
        if isinstance(current[1], ConfigText):
            def typed(text):
                current[1].value = text
                self["config"].invalidateCurrent()
            self.keyboard(current[0], current[1].value, typed)
        elif isinstance(current[1], ConfigSelection) and not isinstance(current[1], ConfigYesNo):
            def chosen(answer):
                if answer:
                    current[1].value = answer[1]
                    self["config"].invalidateCurrent()
            entries = getattr(current[1], "entries", [])
            values = [v for v, unused in entries]
            self.session.openWithCallback(
                chosen, ChoiceBox, title=current[0], list=[
                    (t, v) for v, t in entries], selection=values.index(
                    current[1].value) if current[1].value in values else 0)
        else:
            self.keyRight()

    def changed(self):
        return any(len(x) > 1 and x[1].isChanged()
                   for x in self["config"].list)

    def keyExit(self):
        if self.changed():
            self.ask(
                _("Close without saving the changes?"),
                self.close,
                always=True)
        else:
            self.close()

    def save(self):
        pass


def element(kind, value, choices=None):
    """the setting used to edit one option"""
    value = u"%s" % (value if value is not None else "")
    try:
        value = str(value)
    except UnicodeEncodeError:  # python 2
        value = value.encode("utf-8")
    if kind == "bool" and value in ("0", "1", ""):
        return NoSave(ConfigYesNo(default=value == "1"))
    if kind == "select" and choices:
        entries = [(str(v), str(t or v)) for v, t in choices]
        if value not in [v for v, t in entries]:
            entries.insert(0, (value, value or _("not set")))
        item = NoSave(ConfigSelection(default=value, choices=entries))
        item.entries = entries
        return item
    if kind == "int" and value.isdigit() and len(value) < 10:
        return NoSave(ConfigInteger(default=int(value), limits=(0, 999999999)))
    if kind == "secret":
        return NoSave(
            ConfigPassword(
                default=value,
                fixed_size=False,
                visible_width=30))
    return NoSave(
        ConfigText(
            default=value,
            fixed_size=False,
            visible_width=30))


def elementValue(item):
    if isinstance(item, ConfigYesNo):
        return "1" if item.value else "0"
    return ("%s" % item.value).strip()
