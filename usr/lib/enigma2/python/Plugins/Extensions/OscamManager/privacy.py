# -*- coding: utf-8 -*-
# Hides names and addresses on the screen, for pictures to publish. Only what
# is shown changes, never the data. No enigma2 imports here.

import re

ON = [False]
LABELS = {"user": "User", "reader": "Reader", "server": "Server"}
NAMES = {}  # real name -> what is shown
COUNT = {}
PATTERN = [None]
# names that every OSCam has and that tell nothing
COMMON = ("dvbapi", "root", "anonymous", "localhost", "autodetected", "unknown", "n/a")
DOTS = u"\u2022\u2022\u2022"

IPV4 = re.compile(r"(?<![\d.])(?!127\.|0\.0\.0\.0)\d{1,3}(?:\.\d{1,3}){3}(?![\d.])")
IPV6 = re.compile(r"(?<![\w:])(?:[0-9a-f]{1,4}:){4,7}[0-9a-f]{1,4}(?![\w:])|(?<![\w:])(?:[0-9a-f]{1,4}:){1,6}:[0-9a-f:]*[0-9a-f](?![\w:])", re.I)
SERIAL = re.compile(r"((?:serial|ser|ird ?id|hexserial|boxid|cardnr|card number)[^:=\n]{0,12}[:=]\s*)[0-9a-f](?:[0-9a-f \-]{4,}[0-9a-f])", re.I)
OPTION = re.compile(r"^(\s*[#;]*\s*)([\w-]+)(\s*=\s*)(.*\S)\s*$")


def learn(kind, name):
    """a name found in the data of OSCam"""
    name = (u"%s" % (name or "")).strip()
    if not name or name in NAMES or name.lower() in COMMON:
        return
    if kind == "host":
        if not re.search(r"[A-Za-z]", name) or "." not in name or "/" in name:
            return  # a number address is found by its form
        NAMES[name] = DOTS
    else:
        COUNT[kind] = COUNT.get(kind, 0) + 1
        NAMES[name] = u"%s %d" % (LABELS[kind], COUNT[kind])
    PATTERN[0] = None


def mask(text):
    if not ON[0] or not text:
        return text
    if text in NAMES:
        return NAMES[text]
    if PATTERN[0] is None:
        # one or two letters would also be found inside ordinary sentences
        words = sorted((x for x in list(NAMES) if len(x) > 2), key=len, reverse=True)
        PATTERN[0] = re.compile(
            r"(?<!\w)(?:%s)(?!\w)" % "|".join(re.escape(x) for x in words) if words else r"(?!)")
    text = PATTERN[0].sub(lambda m: NAMES.get(m.group(0), DOTS), text)
    text = SERIAL.sub(lambda m: m.group(1) + DOTS, text)
    return IPV6.sub(DOTS, IPV4.sub(DOTS, text))


def maskRow(row):
    if not ON[0]:
        return row
    row = dict(row)
    for key in ("t", "s", "v", "vs", "full"):
        if row.get(key):
            row[key] = mask(row[key])
    return row


def maskLine(line, isSecret):
    """a line of a configuration file: passwords and keys too"""
    if not ON[0]:
        return line
    m = OPTION.match(line)
    if m and (isSecret(m.group(2).lower(), m.group(4)) or re.search("pwd|pass", m.group(2).lower())):
        return m.group(1) + m.group(2) + m.group(3) + DOTS
    line = re.sub(r"(?i)\b[0-9a-f]{32,}\b", DOTS, line)
    return mask(line)
