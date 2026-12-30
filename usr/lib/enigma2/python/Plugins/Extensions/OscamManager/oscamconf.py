# -*- coding: utf-8 -*-
# Reads and edits OSCam ini style files (oscam.conf, oscam.server, oscam.user,
# oscam.services). Comments, unknown options and the order of the lines
# are kept.

import re


class Section(object):
    def __init__(self, name, header=None):
        self.name = name
        self.header = header
        self.lines = []

    def _find(self, option):
        option = option.lower()
        for i, line in enumerate(self.lines):
            name = splitLine(line)[0]
            if name == option:
                return i
        return -1

    def get(self, option, default=None):
        i = self._find(option)
        return splitLine(self.lines[i])[1] if i >= 0 else default

    def has(self, option):
        return self._find(option) >= 0

    def options(self):
        return [x for x in (splitLine(line) for line in self.lines) if x[0]]

    def set(self, option, value):
        value = (u"%s" % value).replace("\r", " ").replace("\n", " ").strip()
        line = u"%-29s = %s" % (option, value)
        i = self._find(option)
        if i >= 0:
            self.lines[i] = line
            return
        # append after the last non empty line, so the blank line between
        # sections stays
        pos = len(self.lines)
        while pos > 0 and not self.lines[pos - 1].strip():
            pos -= 1
        self.lines.insert(pos, line)

    def remove(self, option):
        i = self._find(option)
        while i >= 0:
            del self.lines[i]
            i = self._find(option)


def splitLine(line):
    text = line.strip()
    if not text or text[0] in "#;" or "=" not in text:
        return None, None
    name, value = text.split("=", 1)
    return name.strip().lower(), value.strip()


class ConfFile(object):
    def __init__(self, text=u""):
        self.sections = [Section(None)]
        for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
            m = re.match(r"^\s*\[(.+?)\]\s*$", line)
            if m:
                self.sections.append(Section(m.group(1).strip(), line))
            else:
                self.sections[-1].lines.append(line)

    def dump(self):
        out = []
        for s in self.sections:
            if s.header is not None:
                out.append(s.header)
            out.extend(s.lines)
        text = u"\n".join(out)
        return text if text.endswith("\n") else text + u"\n"

    def all(self, name):
        return [s for s in self.sections if s.name and s.name.lower() ==
                name.lower()]

    def section(self, name, create=False):
        found = self.all(name)
        if found:
            return found[0]
        return self.add(name) if create else None

    def named(self, section, option, value):
        """the [reader] with this label, the [account] with this user"""
        for s in self.all(section):
            if s.get(option) == value:
                return s
        return None

    def add(self, name):
        last = self.sections[-1]
        if (last.header is not None or any(x.strip() for x in last.lines)) and (
                not last.lines or last.lines[-1].strip()):
            last.lines.append(u"")
        s = Section(name, u"[%s]" % name)
        self.sections.append(s)
        return s

    def delete(self, section):
        self.sections.remove(section)
