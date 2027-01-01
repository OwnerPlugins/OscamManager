# -*- coding: utf-8 -*-
# Guide by topic and explanation of the single options (HELP key).

from Components.ActionMap import ActionMap
from Components.Label import Label

from .__init__ import HOMEPAGE, _, __version__
from .optionhelp import OPTIONS
from .ui import BACK, S, TEXT, Base, Panel, box, color, label, line, keysSkin, panelX, PANELW, SCREENH

# plain Labels divided in pages: ScrollLabel stays empty on some images
FONT = 25
LINEHEIGHT = 34
CHARS = 44  # in a line, on the safe side
LINES = 22


def topics():
    """name, title, paragraphs"""
    return [
        ("start", _("First steps"), [
            _("The plugin talks to OSCam through its web interface. On this receiver the address, the port and the password are read from oscam.conf: there is nothing to set."),
            _("The files are always the ones OSCam is using: there is nothing to import. Their folder is written under OSCam configuration and Files. If the plugin does not find it, set it with MENU, Plugin settings."),
            _("If you read \"offline\": check that OSCam is running and that [webif] in oscam.conf has httpport and 127.0.0.1 in httpallowed."),
            _("To change something the web interface must not be read only: httpreadonly = 0. If it is, the plugin offers to change it."),
            _("OSCam stopped: the red key of the main menu starts it, in the same way as the last time. If the plugin never saw it running, it shows the scripts and programs it finds and you choose."),
            _("Pictures for a forum: MENU, Hide names and addresses. The forms to edit still show the real data."),
            _("More than one OSCam on this receiver: the plugin follows the one that answers. Servers shows them all."),
            _("OSCam on another receiver: menu Servers, green key, enter address, port, user and password of its web interface, then OK to use it."),
        ]),
        ("keys", _("Remote control"), [
            _("The colour keys act on the selected row. What they do is written at the bottom."),
            _("OK opens the details. MENU shows the other commands of the screen."),
            _("HELP explains the screen. In a form it explains the selected option."),
            _("In a form: left and right change a value, OK opens the keyboard or the list of values, green saves, red cancels, blue puts the default value back."),
        ]),
        ("users", _("Users"), [
            _("A user is who asks OSCam for a channel: this receiver (dvbapi) or another one of the house."),
            _("New user: Users, blue key. Enter User and Password, then a Group: the user sees only the readers that have at least one group in common."),
            _("Red disables the user without deleting it. MENU deletes it."),
            _("For this receiver the user must be the same written in the DVB-API section, option user."),
        ]),
        ("readers", _("Readers and cards"), [
            _("A reader is a card slot, or an USB card reader."),
            _("New reader: Readers and cards, blue key, From a template. The template already has protocol, device and speed: usually it is enough to save."),
            _("Internal slots: protocol internal, device /dev/sci0 for the first and /dev/sci1 for the second."),
            _("Green bar and Card OK: the card works. Needs init: the card is not read. Check that it is the right way round, then device, detect and mhz."),
            _("Only one active reader for each slot."),
        ]),
        ("templates", _("Templates"), [
            _("A template is a text file with values already filled in. Yours go in /etc/enigma2/oscammanager/templates and end with .template."),
            _("Example:") + "\n# name: My card\n[reader]\nlabel = my-card\nprotocol = internal\ndevice = /dev/sci0",
            _("It may contain [reader], [account] or the sections of oscam.conf. An empty value changes nothing."),
            _("From a reader, MENU, Save as template: makes one from a reader that works, without keys and passwords."),
        ]),
        ("import", _("Import keys from a file"), [
            _("Long keys do not have to be typed. Write them in a text file, for example:") + "\nrsakey = 0123AB...",
            _("Copy the file to /etc/enigma2/oscammanager/import, to /tmp or to an USB stick."),
            _("A file kept elsewhere: choose Whole receiver and open its folder."),
            _("Open the reader, MENU, Import keys from a file. The length is checked before saving: OSCam drops without a message the keys of the wrong length."),
            _("The plugin contains no keys."),
        ]),
        ("config", _("OSCam configuration"), [
            _("Every section of oscam.conf has its own form. HELP explains the selected option."),
            _("OSCam reads oscam.conf only when it starts: after saving, the plugin asks if it has to restart it."),
            _("Minimum for this receiver: section DVB-API with enabled = yes, boxtype and user. The template This receiver (DVB-API) fills them in."),
            _("Comments and options that the plugin does not know stay in the file."),
        ]),
        ("files", _("Files and backups"), [
            _("Files shows them line by line. OK changes the line, red deletes it, green adds one, yellow loads a whole file, blue saves."),
            _("Before every save the old version goes to /etc/enigma2/oscammanager/backup. The last 5 are kept."),
            _("To go back: open the file, MENU, Restore backup, then blue to save."),
            _("OSCam rewrites oscam.server and oscam.user when readers or users are switched on or off: options it does not know are lost."),
        ]),
        ("log", _("Live log"), [
            _("Green: answered. Red: not found or timeout. OK shows the whole line, MENU filters by text."),
            _("Clear empties the screen and the log file, if there is one. The lines that come later appear again."),
            _("Debug: leave it at 0. Raise it only to look for a problem, then put it back to 0."),
        ]),
        ("problems", _("If a channel does not open"), [
            _("1. Readers and cards: the reader must be green, with Card OK."),
            _("2. Card entitlements: the package must be valid."),
            _("3. Connected clients: with the channel on, dvbapi must be there. If it is missing, check the DVB-API section."),
            _("4. Users and readers must have a group in common."),
            _("5. Live log: not found means that no reader has this channel, timeout means that the reader did not answer in time."),
        ]),
        ("about", _("About"), [
            "OscamManager %s\n%s" % (__version__, _("Manages OSCam from the TV")),
            _("Updates: the plugin looks for them on GitHub once a day and asks before installing. By hand: MENU, Look for updates."),
            _("Author:") + " Lululla\n" + HOMEPAGE,
            _("Credits") + "\n"
            + "Pr2: " + _("the idea, and the picon lookup") + "\n"
            + "puhvogel, Pr2, lareq: " + _("OscamStatus, from which the server list format comes") + "\n"
            + "OSCam team: " + _("OSCam, and the manual shown by the HELP key"),
            _("Free software, GNU GPL license. No warranty."),
            _("The plugin contains no keys."),
        ]),
    ]


def hints():
    """short explanations of the most used options, translated"""
    return {
        "reader": {
            "label": _("Name of the reader. It must be unique."),
            "enable": _("yes: the reader is used. no: it stays in the file but is off."),
            "protocol": _("Type of reader. internal: slot of the receiver. smargo, smartreader, mouse: USB readers."),
            "device": _("Where the reader is: /dev/sci0 and /dev/sci1 for the internal slots, /dev/ttyUSB0 for many USB readers."),
            "group": _("Numbers from 1 to 64. Users with the same group can use this reader."),
            "caid": _("Encryption systems the reader answers for. Empty: OSCam reads it from the card."),
            "ident": _("Providers the reader answers for, written as CAID:provider."),
            "services": _("Service groups allowed on this reader. With ! in front: forbidden."),
            "detect": _("Signal that tells if the card is inserted. For internal slots: cd."),
            "mhz": _("Speed of the reader. 357 is the normal value. Too high: the card answers badly."),
            "cardmhz": _("Normal speed of the card. Almost always 357."),
            "emmcache": _("How the updates of the card are written. Common value: 1,3,2,0."),
            "audisabled": _("yes: the card is never updated by this reader."),
            "rsakey": _("Key for some cards: 128 or 240 digits. Use Import keys from a file in the menu of the reader."),
            "boxkey": _("Key that ties the card to its receiver. Use Import keys from a file in the menu of the reader."),
        },
        "account": {
            "user": _("Name of the user. It must be unique."),
            "pwd": _("Password of the user."),
            "disabled": _("yes: the user cannot connect."),
            "group": _("Numbers from 1 to 64. The user can use the readers with the same group."),
            "au": _("Lets the card be updated through this user. 1: automatic. Or the label of one reader."),
            "uniq": _("Limits the same user connected more than once. 0: no limit. 1: one connection only."),
            "expdate": _("Last day on which the user is valid, as YYYY-MM-DD. Empty: no end."),
            "monlevel": _("What the user can see with a monitor program. 0: nothing."),
            "services": _("Service groups allowed to this user. With ! in front: forbidden."),
            "max_connections": _("Highest number of connections of this user."),
        },
        "dvbapi": {
            "enabled": _("yes: OSCam opens the channels of this receiver. Without it the TV stays dark."),
            "user": _("Name of the user in oscam.user that this receiver uses."),
            "boxtype": _("Type of receiver. For Enigma2: dreambox."),
            "au": _("Updates of the card while watching. 1: yes."),
            "pmt_mode": _("How OSCam learns the channel from the receiver. 0 is right for almost all images."),
        },
        "webif": {
            "httpport": _("Port of the web interface. With + in front it uses SSL. If you change it, change it in the server profile too."),
            "httpuser": _("User of the web interface."),
            "httppwd": _("Password of the web interface."),
            "httpallowed": _("Addresses that can open the web interface. Always keep 127.0.0.1, or this plugin stops working."),
            "httpreadonly": _("yes: nothing can be changed, not even with this plugin."),
        },
        "global": {
            "logfile": _("File in which the log is written. Empty: no file."),
            "maxlogsize": _("Size in KB at which the log file starts again."),
            "loghistorylines": _("Lines kept in memory for the live log. 0: the live log stays empty."),
            "clienttimeout": _("How long OSCam looks for an answer, in milliseconds."),
            "fallbacktimeout": _("After this time, in milliseconds, the fallback readers are asked too."),
            "preferlocalcards": _("Uses the cards of this receiver before the others."),
        },
    }


def wrapped(text):
    """how many lines a text takes, a little pessimistic"""
    total = 0
    for part in text.split("\n"):
        length = 0
        lines = 1
        for word in part.split(" "):
            while len(word) > CHARS:
                word = word[CHARS:]
                lines += 1
            if length and length + 1 + len(word) > CHARS:
                lines += 1
                length = len(word)
            else:
                length += len(word) + (1 if length else 0)
        total += lines
    return total


def paginate(paragraphs):
    """paragraphs grouped in pages; one too long is divided at the words"""
    pieces = []
    for text in paragraphs:
        if wrapped(text) <= LINES:
            pieces.append(text)
            continue
        part = ""
        for word in text.replace("\n", " \n ").split(" "):
            longer = part + ("" if not part or part.endswith("\n")
                             or word == "\n" else " ") + word
            if wrapped(longer) > LINES:
                pieces.append(part.strip())
                longer = word
            part = longer
        if part.strip():
            pieces.append(part.strip())
    pages = [""]
    for text in pieces:
        joined = pages[-1] + "\n\n" + text if pages[-1] else text
        if wrapped(joined) > LINES and pages[-1]:
            pages.append(text)
        else:
            pages[-1] = joined
    return pages


def optionText(section, option):
    """our explanation, then the one of the OSCam manual"""
    parts = []
    hint = hints().get(section, {}).get(option)
    if hint:
        parts.append(hint)
    values, text = OPTIONS.get(section, {}).get(option, ("", ""))
    if text:
        parts.append(_("From the OSCam manual:") + "\n" + option +
                     (" = " + values if values else "") + "\n" + text)
    return parts or [_("The OSCam manual says nothing about this option.")]


class Text(Base):
    """pages of text; pages is a list of (title, paragraphs), up and down change the entry"""

    def __init__(self, session, entries, index=0, sub="OscamManager"):
        out = [
            '<screen name="OscamManagerText" title="OscamManager" flags="wfNoBorder" position="%d,0" size="%d,%d" backgroundColor="%s">' %
            (panelX(), S(PANELW), SCREENH, color(BACK))]
        out.append(
            label(
                "source", "title", box(
                    36, 24, 648, 46), 34, wrap=False))
        out.append(
            label(
                "source", "sub", box(
                    36, 70, 500, 32), 22, 0xa3b0bd, wrap=False))
        out.append(
            label(
                "source", "state", box(
                    540, 70, 144, 32), 22, 0xa3b0bd, "right", wrap=False))
        out.append(line(0, 122, PANELW, 2, 0x2a3644))
        out.append(
            '<widget name="text" %s font="Regular;%d" halign="left" valign="top" foregroundColor="%s" backgroundColor="%s" transparent="1" zPosition="2"/>' %
            (box(
                36,
                142,
                648,
                794),
                S(FONT),
                color(TEXT),
                color(BACK)))
        out.append(
            label(
                "source", "hint", box(
                    36, 944, 648, 36), 21, 0xa3b0bd, wrap=False))
        out.append(line(0, 988, PANELW, 2, 0x2a3644))
        out += keysSkin(36, 1006, 150)
        out.append("</screen>")
        self.skin = "\n".join(out)
        self.skinName = ["OscamManagerText"]
        self.entries = entries
        self.entry = index
        self.sheet = 0
        self.sheets = [""]
        Base.__init__(self, session, None, "", sub)
        self["text"] = Label("")
        self["moves"] = ActionMap(["DirectionActions"], {
            "left": lambda: self.turn(-1),
            "right": lambda: self.turn(1),
            "up": lambda: self.move(-1),
            "down": lambda: self.move(1),
        }, -1)
        # a method: OpenPLi gives anything else to exec()
        self.onLayoutFinish.append(self.start)

    def start(self):
        self.move(0)

    def move(self, step):
        self.entry = max(0, min(len(self.entries) - 1, self.entry + step))
        title, paragraphs = self.entries[self.entry]
        self["title"].text = title
        self.sheets = paginate(paragraphs)
        self.sheet = 0
        self.turn(0)

    def turn(self, step):
        self.sheet = max(0, min(len(self.sheets) - 1, self.sheet + step))
        self["text"].setText(self.sheets[self.sheet])
        many = len(self.sheets) > 1
        self["state"].text = "%d / %d" % (self.sheet + 1,
                                          len(self.sheets)) if many else ""
        moves = [_("left / right: page")] if many else []
        if len(self.entries) > 1:
            moves.append(_("up / down: topic"))
        self.setHint("   ".join(moves))
        self.setKeys((_("Close"), self.close))

    def keyOk(self):
        if self.sheet + 1 < len(self.sheets):
            self.turn(1)
        else:
            self.close()

    def keyHelp(self):
        self.close()


class Guide(Panel):
    ITEM = 66

    def __init__(self, session, client=None):
        Panel.__init__(self, session, client, _("Guide"), "OscamManager")

    def start(self):
        entries = topics()
        self.setRows([{"t": title, "icon": "guide", "ok": lambda i=i: openTopic(
            self.session, i)} for i, (unused, title, text) in enumerate(entries)])
        self.setKeys((_("Close"), self.close))
        self.setHint(_("HELP opens the right page from every screen"))

    def refresh(self):
        pass

    def keyHelp(self):
        self.close()


def openTopic(session, which):
    entries = topics()
    if not isinstance(which, int):
        names = [e[0] for e in entries]
        which = names.index(which) if which in names else 0
    session.open(Text, [(title, text)
                 for unused, title, text in entries], which, _("Guide"))


def openOption(session, section, option, title, filename):
    session.open(
        Text, [
            (title, optionText(
                section, option))], 0, "%s   %s" %
        (filename, option))
