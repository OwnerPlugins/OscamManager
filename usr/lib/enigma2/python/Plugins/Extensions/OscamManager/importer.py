# -*- coding: utf-8 -*-
# Templates and import of long keys from text files. The plugin ships no key at all:
# everything read here comes from files the user put on the receiver.
# No enigma2 imports, so it can be tested alone.

import io
import os
import re

from .oscamapi import DATADIR, decode
from .oscamconf import ConfFile, splitLine
from .schema import READER

TEMPLATEDIR = os.path.join(DATADIR, "templates")
IMPORTDIR = os.path.join(DATADIR, "import")
MAXSIZE = 1024 * 1024
NEVERSAVED = ("user", "password", "key", "pincode", "label")


def hexLengths():
    """option -> function telling if a number of hex digits is accepted by OSCam"""
    rules = {
        "rsakey": lambda n: n in (128, 240),
        "boxkey": lambda n: 0 < n <= 64 and n % 8 == 0,
        "deskey": lambda n: 0 < n <= 256 and n % 16 == 0,
        "cwpkkey": lambda n: 0 < n <= 32 and n % 2 == 0,
    }
    for unused, fields in READER:
        for f in fields:
            if f[2] == "hex" and f[6]:
                rules[f[0]] = lambda n, size=f[6]: n == size * 2
    return rules


RULES = hexLengths()
SECRETS = set(RULES) | set(["k1_generic",
                            "k1_unique",
                            "aeskeys",
                            "tongfang3_deskey",
                            "ins7e",
                            "ins7e11",
                            "ins2e06",
                            "ins42",
                            "boxid"])


def cleanHex(text):
    """the hex digits, or None if there is anything else"""
    text = re.sub(r"0x", "", text, flags=re.I)
    text = re.sub(r"[\s,;:{}\"']", "", text)
    return text.upper() if text and re.match(r"^[0-9A-Fa-f]+$", text) else None


def readText(path, limit=MAXSIZE):
    if os.path.getsize(path) > limit:
        raise ValueError("size")
    with io.open(path, "rb") as f:
        data = f.read()
    if b"\0" in data:
        raise ValueError("binary")
    return decode(data)[0].replace(
        u"\ufeff",
        u"").replace(
        "\r\n",
        "\n").replace(
            "\r",
        "\n")


def parseKeys(text):
    """returns (named, loose): named is a list of (option, hex, valid),
    loose is a hex block without a name, to be assigned by the user"""
    named = []
    current = None
    loose = []
    for line in text.split("\n"):
        stripped = line.strip()
        if not stripped or stripped[0] in "#;[":
            current = None
            continue
        name, value = splitLine(stripped)
        if name is None:
            m = re.match(r"^([A-Za-z][A-Za-z0-9_]+)\s*:\s*(.*)$", stripped)
            if m and m.group(1).lower() in RULES:
                name, value = m.group(1).lower(), m.group(2)
        if name is not None:
            current = None
            if name in RULES:
                current = [
                    name, cleanHex(value) or (
                        "" if not value else None)]
                named.append(current)
            continue
        digits = cleanHex(stripped)
        if current is not None and current[1] is not None and digits:
            current[1] += digits  # value wrapped on several lines
        elif digits:
            loose.append(digits)
        else:
            current = None
    result = [(n, v or "", bool(v) and RULES[n](len(v))) for n, v in named]
    return result, "".join(loose)


def fitting(digits):
    return sorted(n for n in RULES if RULES[n](len(digits)))


class Template(object):
    def __init__(self, path, text):
        self.path = path
        self.conf = ConfFile(text)
        self.name = os.path.splitext(os.path.basename(path))[0]
        self.description = ""
        for line in self.conf.sections[0].lines:
            m = re.match(
                r"^\s*#\s*(name|description)\s*:\s*(.+?)\s*$",
                line,
                re.I)
            if m:
                setattr(self, m.group(1).lower(), m.group(2))

    def kinds(self):
        return [s.name.lower() for s in self.conf.sections if s.name]


def templates(shipped, kind=None):
    result = []
    for folder in (TEMPLATEDIR, shipped):
        if not os.path.isdir(folder):
            continue
        for name in sorted(os.listdir(folder)):
            if not name.lower().endswith((".template", ".tpl")):
                continue
            try:
                t = Template(
                    os.path.join(
                        folder, name), readText(
                        os.path.join(
                            folder, name)))
            except (IOError, OSError, ValueError):
                continue
            if t.kinds() and (kind is None or kind in t.kinds()):
                result.append(t)
    return result


def applySection(source, target, skip=()):
    """copies the options that have a value; an empty one in the template changes nothing"""
    count = 0
    for option, value in source.options():
        if value and option not in skip:
            target.set(option, value)
            count += 1
    return count


def uniqueName(conf, section, option, wanted):
    name, i = wanted, 2
    while conf.named(section, option, name):
        name = "%s-%d" % (wanted, i)
        i += 1
    return name


def isSecret(option, value):
    """also options this plugin does not know: a long hex value is a key, whatever its name"""
    return option in NEVERSAVED or option in SECRETS or "key" in option or len(
        cleanHex(value) or "") >= 32


def readerTemplate(name, section):
    """text of a template made from an existing reader, without names, passwords and keys"""
    lines = [u"# name: %s" % name, u"", u"[reader]"]
    for option, value in section.options():
        if value and not isSecret(option, value):
            lines.append(u"%-29s = %s" % (option, value))
    return u"\n".join(lines) + u"\n"


def saveTemplate(name, text):
    if not os.path.isdir(TEMPLATEDIR):
        os.makedirs(TEMPLATEDIR, 0o755)
    path = os.path.join(
        TEMPLATEDIR,
        (re.sub(
            r"[^A-Za-z0-9_. -]",
            "_",
            name).strip(" .") or "template") +
        ".template")
    with io.open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return path
