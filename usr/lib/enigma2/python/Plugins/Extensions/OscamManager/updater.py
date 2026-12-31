# -*- coding: utf-8 -*-
# ===============================================================================
# This is free software; you can redistribute it and/or modify it under
# the terms of the GNU General Public License as published by the Free
# Software Foundation; either version 3, or (at your option) any later
# version.
# ===============================================================================
# Looks for a new version on GitHub and installs it. Only GitHub, only with its
# certificate checked. The new folder takes the place of the old one when it is
# complete; if something fails the old one stays. No enigma2 imports here.

import io
import os
import re
import shutil
import ssl
import tarfile
from urllib.error import HTTPError
from urllib.request import Request, urlopen

VERSION = re.compile(r"""^__version__\s*=\s*["'](\d+(?:\.\d+)*)["']""", re.M)
REPO = "OwnerPlugins/OscamManager"
RAW = "https://raw.githubusercontent.com/%s/main/" % REPO
ARCHIVE = "https://codeload.github.com/%s/tar.gz/refs/" % REPO
INSIDE = "usr/lib/enigma2/python/Plugins/Extensions/OscamManager/"
FOLDER = os.path.dirname(os.path.abspath(__file__))
MAXSIZE = 10 * 1024 * 1024
MAXFILES = 40 * 1024 * 1024


class UpdateError(Exception):
    """code: network, certificate, package, space"""

    def __init__(self, code, detail=""):
        Exception.__init__(self, code, detail)
        self.code = code
        self.detail = detail


def number(version):
    parts = [int(x) for x in version.split(".")]
    while parts and not parts[-1]:  # 1.1 and 1.1.0 are the same
        parts.pop()
    return parts


def fetch(url, limit):
    try:
        answer = urlopen(Request(url, headers={"User-Agent": "OscamManager", "Cache-Control": "no-cache"}),
                         timeout=20, context=ssl.create_default_context())
        try:
            data = answer.read(limit + 1)
        finally:
            answer.close()
    except HTTPError as err:
        raise UpdateError("network", "HTTP %d" % err.code)
    except Exception as err:
        text = str(err)
        raise UpdateError("certificate" if "CERTIFICATE" in text.upper() else "network", text)
    if len(data) > limit:
        raise UpdateError("package")
    return data


def readVersion(text):
    m = VERSION.search(text)
    if not m:
        raise UpdateError("package")
    return m.group(1)


def check(installed):
    """(version, changes) when GitHub has a newer one, otherwise None"""
    found = readVersion(fetch(RAW + INSIDE + "__init__.py", 65536).decode("utf-8", "replace"))
    if number(found) <= number(installed):
        return None
    try:
        text = fetch(RAW + "CHANGES.txt", 65536).decode("utf-8", "replace")
    except UpdateError:  # the list of the changes is not necessary
        text = ""
    return found, changes(text, found)


def changes(text, version):
    """the lines under "version - title", up to the empty line"""
    result = []
    inside = False
    for row in text.splitlines():
        row = row.strip()
        if inside:
            if not row:
                break
            result.append(row if len(row) <= 110 else row[:107] + "...")
        elif row.split(" ")[0] == version:
            inside = True
    return result[:6]


def unpack(data, folder):
    """only the files of the plugin; anything unusual is refused"""
    size = 0
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
        for item in tar:
            name = item.name.split("/", 1)[1] if "/" in item.name else ""
            if not name.startswith(INSIDE) or item.isdir():
                continue
            name = name[len(INSIDE):]
            size += item.size
            if not item.isfile() or ".." in name.split("/") or name.startswith("/") or size > MAXFILES:
                raise UpdateError("package", name)
            path = os.path.join(folder, name)
            if not os.path.isdir(os.path.dirname(path)):
                os.makedirs(os.path.dirname(path))
            with io.open(path, "wb") as f:
                f.write(tar.extractfile(item).read())
            os.chmod(path, 0o644)


def verify(folder, version):
    """complete, of the right version and readable by the Python of this receiver"""
    for name in ("plugin.py", "__init__.py", "OscamManager.png"):
        if not os.path.isfile(os.path.join(folder, name)):
            raise UpdateError("package", name)
    for name in os.listdir(folder):
        if name.endswith(".py"):
            with io.open(os.path.join(folder, name), encoding="utf-8") as f:
                text = f.read()
            compile(text, name, "exec")
            if name == "__init__.py" and readVersion(text) != version:
                raise UpdateError("package", "version")


def install(version):
    try:
        data = fetch(ARCHIVE + "tags/v" + version, MAXSIZE)
    except UpdateError as err:
        if err.detail != "HTTP 404":
            raise
        data = fetch(ARCHIVE + "heads/main", MAXSIZE)  # the tag is not there yet
    # beside the plugin, so the exchange is only a change of name
    new, old = FOLDER + ".new", FOLDER + ".old"
    try:
        for path in (new, old):
            shutil.rmtree(path, ignore_errors=True)
        os.makedirs(new)
        unpack(data, new)
        verify(new, version)
        os.rename(FOLDER, old)
        try:
            os.rename(new, FOLDER)
        except OSError:
            os.rename(old, FOLDER)
            raise
        os.system("sync")
    except (IOError, OSError) as err:
        raise UpdateError("space", str(err))
    except (SyntaxError, ValueError, tarfile.TarError, EOFError) as err:
        raise UpdateError("package", str(err))
    finally:
        for path in (new, old):
            shutil.rmtree(path, ignore_errors=True)
