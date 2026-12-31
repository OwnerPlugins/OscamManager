# -*- coding: utf-8 -*-
# Talks to the OSCam web interface. No enigma2 imports here, so it can be
# tested alone.

import glob
import io
import json
import os
import re
import ssl
import time
import xml.dom.minidom
from threading import RLock

from . import process
from .oscamconf import ConfFile

try:
    from urllib.request import Request, HTTPSHandler, HTTPPasswordMgrWithDefaultRealm, HTTPDigestAuthHandler, ProxyHandler, build_opener
    from urllib.parse import unquote_plus, urlencode
    from urllib.error import HTTPError
except ImportError:  # python 2
    from urllib import unquote_plus, urlencode
    from urllib2 import Request, HTTPSHandler, HTTPPasswordMgrWithDefaultRealm, HTTPDigestAuthHandler, ProxyHandler, HTTPError, build_opener

try:
    from html import unescape
except ImportError:  # python 2
    from HTMLParser import HTMLParser
    unescape = HTMLParser().unescape

DATADIR = "/etc/enigma2/oscammanager"
BACKUPS = 5
# OSCam refuses larger requests unless httpmaxrequestsize is raised
# (default 102400)
MAXPOST = 95000
VERSIONFILES = ("/tmp/.oscam/oscam.version", "/tmp/oscam.version")
VERSIONGLOB = "/tmp/*/oscam.version"
FORCED = [""]  # folder chosen in the settings of the plugin, empty = automatic
CONFDIRS = (
    "/etc/tuxbox/config",
    "/etc/tuxbox/oscam",
    "/etc/oscam",
    "/etc/tuxbox",
    "/etc/tuxbox/config/oscam",
    "/etc/tuxbox/config/oscam-emu",
    "/usr/keys",
    "/var/keys")

# file name, saved by OSCam itself (writable)
FILES = [
    ("oscam.version", False), ("oscam.conf", True), ("oscam.server", True), ("oscam.user", True),
    ("oscam.dvbapi", True), ("oscam.services", True), ("oscam.provid", True), ("oscam.srvid", True),
    ("oscam.srvid2", True), ("oscam.tiers", True), ("oscam.whitelist", True), ("oscam.ratelimit", True),
    ("oscam.fakecws", True), ("SoftCam.Key", True), ("constant.cw", True),
    ("sc.info", False), ("share.info", False), ("share.onl", False), ("gbox.ver", False),
    ("attack.txt", False), ("stats.info", False), ("expired.info", False), ("info.log", False),
]


# titles of the web page of the card that are shown
CARDINFO = ("cardsystem", "valid to", "maturity", "rom", "credit (nds)")


class OscamError(Exception):
    """code is a short key, the user interface turns it into a translated text"""

    def __init__(self, code, detail=""):
        Exception.__init__(self, code)
        self.code = code
        self.detail = detail


def decode(data):
    try:
        return data.decode("utf-8"), "utf-8"
    except UnicodeDecodeError:
        return data.decode("latin-1"), "latin-1"


def num(value, default=0):
    """first number found in an OSCam value such as '18420', ' (99.40 %)' or '-1'"""
    text = re.sub(r"(?<=\d)[,'](?=\d{3}(?!\d))", "", u"%s" % value)  # 31,206
    m = re.search(r"-?\d+(\.\d+)?", text)
    if not m:
        return default
    return float(m.group(0)) if m.group(1) else int(m.group(0))


def plain(value):
    return re.sub(
        r"\s+",
        " ",
        unescape(
            re.sub(
                r"<[^>]*>",
                " ",
                u"%s" %
                (value or "")))).strip()


def configDir():
    """folder of the OSCam of this receiver: the one that is running. The one
    chosen by the user counts when it is running, or when none can be found"""
    if FORCED[0]:
        running = instances()
        active = [x["folder"] for x in running if x["web"]]
        if not running or FORCED[0] in active or not active:
            return FORCED[0]
        return active[0]
    return foundDir()


def versionFiles():
    """(folder, pid) of every oscam.version, the newest first"""
    names = list(VERSIONFILES) + glob.glob(VERSIONGLOB)
    for args in process.running().values():
        folder = process.option(args, "-t", "--temp-dir")
        if folder:
            names.append(os.path.join(folder, "oscam.version"))
    found = []
    for name in set(os.path.realpath(x) for x in names):
        try:
            with io.open(name, encoding="utf-8", errors="ignore") as f:
                text = f.read()
            when = os.path.getmtime(name)
        except (IOError, OSError):
            continue
        folder = declaredDir(text)
        pid = re.search(r"^PID:[ \t]*(\d+)", text, re.M)
        if folder and os.path.isfile(os.path.join(folder, "oscam.conf")):
            found.append((when, folder, int(pid.group(1)) if pid else 0))
    return [x[1:] for x in sorted(found, reverse=True)]


def usualDirs():
    """the usual folders, and those inside them, that hold an oscam.conf"""
    result = []
    for folder in CONFDIRS:
        for path in [folder] + sorted(glob.glob(os.path.join(folder, "*"))):
            path = path.rstrip("/") or "/"
            if path not in result and os.path.isfile(
                    os.path.join(path, "oscam.conf")):
                result.append(path)
    return result


def webPort(folder):
    """httpport written in the oscam.conf of this folder, 0 if there is none"""
    try:
        with io.open(os.path.join(folder, "oscam.conf"), "rb") as f:
            section = ConfFile(decode(f.read())[0]).section("webif")
    except (IOError, OSError):
        return 0
    return int(num((section.get("httpport") if section else "") or 0))


def instances():
    """every OSCam that is running here: folder, pid, port and "web", False when
    its web interface does not answer. First the ones that answer, then the
    last started"""
    found = process.running()
    declared = versionFiles()
    result = []
    unknown = []

    def add(folder, pid, used):
        port = webPort(folder)
        result.append({"folder": folder.rstrip("/") or "/", "pid": pid,
                       "port": port, "web": used is None or port in used})

    for pid in process.roots(found):
        group = process.family(pid, found)
        used = process.ports(group)
        folder = process.option(found[pid], "-c", "--config-dir")
        if not folder:
            folder = next((d for d, p in declared if p in group), None)
        if folder and os.path.isfile(os.path.join(folder, "oscam.conf")):
            add(folder, pid, used)
        else:
            unknown.append((pid, used))
    # started without -c: the folder is the one with the port on which it answers
    for pid, used in unknown:
        taken = [x["folder"] for x in result]
        free = [x for x in [d for d, p in declared] +
                usualDirs() if x not in taken]
        if used:
            free = [x for x in free if webPort(x) in used] or free
        if free:
            add(free[0], pid, used)
    # an OSCam whose program has another name: only if it answers on its port
    for folder, pid in declared:
        if pid > 1 and pid not in found and folder not in [
                x["folder"] for x in result] and process.parent(pid):
            used = process.ports([pid])
            if used and webPort(folder) in used:
                add(folder, pid, used)
    return sorted(result, key=lambda x: (not x["web"], -process.started(x["pid"])))


def foundDir():
    """the OSCam that is running, then what the last one declared, then the usual folders"""
    active = instances()
    if active:
        return active[0]["folder"]
    for folder, unused in versionFiles():
        return folder
    return next(iter(usualDirs()), None)


def declaredDir(text):
    m = re.search(r"^ConfigDir:[ \t]*(\S.*?)[ \t]*$", text, re.M)
    return (m.group(1).rstrip("/") or "/") if m else None


class OscamClient(object):
    def __init__(self, server, timeout=8):
        self.server = server
        self.timeout = timeout
        self.lock = RLock()
        self.readonly = False
        self.confdir = None
        host = server.serverIP
        if ":" in host and not host.startswith("["):
            host = "[%s]" % host
        self.base = "%s://%s:%s" % ("https" if server.useSSL else "http",
                                    host, server.serverPort)
        handlers = [ProxyHandler({})]
        if server.useSSL:
            # OSCam creates its own certificate, there is no authority to check
            # it against
            context = ssl.create_default_context()
            context.check_hostname = False
            context.verify_mode = ssl.CERT_NONE
            handlers.append(HTTPSHandler(context=context))
        if server.username:
            manager = HTTPPasswordMgrWithDefaultRealm()
            manager.add_password(
                None,
                self.base,
                server.username,
                server.password)
            handlers.append(HTTPDigestAuthHandler(manager))
        self.opener = build_opener(*handlers)

    def isLocal(self):
        return self.server.serverIP in ("127.0.0.1", "localhost", "::1")

    def fetch(self, page, params=None):
        pairs = [(k, (u"%s" % v).encode("utf-8")) for k, v in (params or [])]
        query = urlencode(pairs)
        url = self.base + "/" + page
        if query:
            url += "?" + query
        try:
            with self.lock:
                answer = self.opener.open(Request(url), timeout=self.timeout)
                try:
                    return answer.read()
                finally:
                    answer.close()
        except HTTPError as err:
            if err.code in (401, 403):
                raise OscamError("auth" if err.code == 401 else "forbidden")
            raise OscamError("http", str(err.code))
        except ValueError as err:  # digest handler: unsupported scheme or algorithm
            raise OscamError("auth", str(err))
        except Exception as err:
            raise OscamError("offline", str(getattr(err, "reason", err)))

    def json(self, part, params=()):
        raw = decode(
            self.fetch(
                "oscamapi.json", [
                    ("part", part)] + list(params)))[0]
        if raw.lstrip().startswith("<"):
            m = re.search(r"<error>(.*?)</error>", raw, re.S)
            raise OscamError("api", plain(m.group(1)) if m else "")
        try:
            data = json.loads(raw, strict=False)["oscam"]
        except (ValueError, KeyError, TypeError):
            try:  # single stray backslashes in names break the answer
                data = json.loads(
                    re.sub(
                        r'\\(?!["\\/bfnrtu])',
                        r"\\\\",
                        raw),
                    strict=False)["oscam"]
            except (ValueError, KeyError, TypeError):
                raise OscamError("format")
        if "error" in data:
            raise OscamError("api", plain(data["error"]))
        self.readonly = str(data.get("readonly", "0")) == "1"
        return data

    def xml(self, part, params=()):
        raw = decode(
            self.fetch(
                "oscamapi.html", [
                    ("part", part)] + list(params)))[0]
        raw = re.sub(u"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", raw)
        raw = re.sub(r"^\s*<\?xml[^>]*\?>", "", raw)
        try:
            dom = xml.dom.minidom.parseString(raw.encode("utf-8"))
        except Exception:
            try:
                dom = xml.dom.minidom.parseString(
                    re.sub(
                        r"&(?!(?:amp|lt|gt|quot|apos|#\d+|#x[0-9a-fA-F]+);)",
                        "&amp;",
                        raw).encode("utf-8"))
            except Exception:
                raise OscamError("format")
        error = dom.getElementsByTagName("error")
        if error:
            raise OscamError("api", xmlText(error[0]))
        return dom

    # --- data -------------------------------------------------------------

    def status(self):
        data = self.json("status")
        clients = data.get("status", {}).get("client", [])
        for c in clients:
            reader = c.get("type") in ("r", "p")
            c["name"] = unquote_plus(str(c.get(
                "rname_enc" if reader else "name_enc", ""))) or unquote_plus(str(c.get("name_enc", "")))
        return data, clients

    def users(self):
        """read as XML because the JSON answer has no plain names"""
        result = []
        for node in self.xml("userstats").getElementsByTagName("user"):
            stats = {}
            for child in (node.getElementsByTagName(
                    "stats") or [node])[0].childNodes:
                if child.nodeType == child.ELEMENT_NODE:
                    stats[child.tagName] = xmlText(child)
            result.append({"name": node.getAttribute("name"),
                           "status": node.getAttribute("status"),
                           "ip": node.getAttribute("ip"),
                           "protocol": node.getAttribute("protocol"),
                           "stats": stats})
        return result

    def readers(self, action=None, label=None):
        params = [("action", action)] if action else []
        if label is not None:
            params.append(("label", label))
        result = self.json("readerlist", params).get("readers", [])
        for r in result:
            r["name"] = unquote_plus(str(r.get("label", "")))
            r["on"] = str(r.get("enabled", "1")) == "1"
            r["status"] = plain(r.get("status"))
        return result

    def entitlements(self, label):
        return self.json(
            "entitlement", [
                ("label", label)]).get(
            "entitlements", [])

    def cardInfo(self, label):
        """what the web page of the card says and the API does not: system, ROM,
        end of validity. [(title, value)], serial numbers are left out"""
        text = decode(self.fetch("entitlements.html", [("label", label)]))[0]
        result = []
        titles = []
        for row in re.findall(r"<TR[^>]*>(.*?)</TR>", text, re.S | re.I):
            heads = [plain(x) for x in re.findall(
                r"<TH[^>]*>(.*?)</TH>", row, re.S | re.I)]
            if heads:
                titles = heads
                continue
            cells = [plain(x) for x in re.findall(
                r"<TD[^>]*>(.*?)</TD>", row, re.S | re.I)]
            if len(cells) == len(titles):
                result += [(t, v) for t, v in zip(titles, cells)
                           if t.lower() in CARDINFO and v and v != "n/a"]
            titles = []
        return result

    def unlockState(self):
        """why OSCam is read only: path of oscam.conf (None if not on this
        receiver), and True if the file itself says so"""
        path = self.localPath("oscam.conf")
        if not path or not os.path.isfile(path):
            return None, False
        with io.open(path, "rb") as f:
            section = ConfFile(decode(f.read())[0]).section("webif")
        value = section.get("httpreadonly") if section else ""
        return path, num(value) != 0

    def unlock(self):
        """httpreadonly = 0 in oscam.conf, then OSCam is started again.
        True if it now accepts changes, False if it must be restarted by hand"""
        path, closed = self.unlockState()
        if not path:
            raise OscamError("readonly")
        if closed:
            with io.open(path, "rb") as f:
                text, encoding = decode(f.read())
            self.backup("oscam.conf", text)
            conf = ConfFile(text)
            conf.section("webif").set("httpreadonly", "0")
            self.writeLocal(path, conf.dump().encode(encoding, "replace"))
        folder = os.path.dirname(path)
        pids = [x["pid"] for x in instances() if x["folder"] == folder]
        if len(pids) != 1 or not process.restart(pids[0]):
            return False
        for unused in range(20):
            try:
                self.json("status")
                break
            except OscamError as err:
                if err.code != "offline":
                    raise
                time.sleep(1)
        else:
            raise OscamError("offline")
        if self.readonly:
            raise OscamError("stillreadonly", path)
        return True

    def readerStats(self, label, action=None):
        params = [("label", label)] + ([("action", action)] if action else [])
        result = []
        for e in self.xml("readerstats", params).getElementsByTagName("ecm"):
            item = dict(
                (k,
                 e.getAttribute(k)) for k in (
                    "caid",
                    "provid",
                    "srvid",
                    "channelname",
                    "avgtime",
                    "lasttime",
                    "rc",
                    "rcs",
                    "lastrequest"))
            item["count"] = num(xmlText(e))
            result.append(item)
        return result

    def failban(self, address=None):
        params = [("action", "delete"), ("intip", address)] if address else []
        result = []
        for e in self.xml("failban", params).getElementsByTagName("ip"):
            result.append({"id": e.getAttribute("ipinteger"),
                           "user": e.getAttribute("user"),
                           "count": e.getAttribute("count"),
                           "date": e.getAttribute("date"),
                           "left": e.getAttribute("secondsleft"),
                           "address": xmlText(e)})
        return result

    def log(self):
        dom = self.xml("status", [("appendlog", "1")])
        node = dom.getElementsByTagName("log")
        return [x.strip() for x in xmlText(node[0]).split("\n")
                if x.strip()] if node else []

    # --- commands ---------------------------------------------------------

    def command(self, part, params):
        """status, userstats and readerlist accept actions; OSCam answers with the new state"""
        data = self.json(part, params)
        if self.readonly:
            raise OscamError("readonly")
        return data

    def page(self, page, params):
        self.json("status")
        if self.readonly:
            raise OscamError("readonly")
        self.fetch(page, params)

    def shutdown(self, action):
        self.json("status")
        if self.readonly:
            raise OscamError("readonly")
        try:
            self.fetch(
                "oscamapi.html", [
                    ("part", "shutdown"), ("action", action)])
        except OscamError as err:
            if err.code != "offline":  # OSCam may close the connection while it stops
                raise

    def debugLevel(self, level):
        self.command("status", [("debug", level)])

    # --- files ------------------------------------------------------------

    def folder(self):
        """where this OSCam, also a remote one, keeps its files"""
        if self.confdir is None:
            try:
                self.confdir = declaredDir(
                    self.readFile("oscam.version")[0]) or ""
            except OscamError:
                return (configDir() or "") if self.isLocal() else ""
        return self.confdir

    def localPath(self, name):
        if not self.isLocal():
            return None
        folder = self.confdir
        if not folder or not os.path.isdir(folder):
            folder = getattr(self.server, "folder", None) or configDir()
        return os.path.join(folder, name) if folder else None

    def readFile(self, name):
        """text, encoding, exists, writable"""
        try:
            raw = self.fetch(
                "oscamapi.html", [
                    ("part", "files"), ("file", name)])
        except OscamError as err:
            path = self.localPath(name)
            if err.code == "offline" and path and os.path.isfile(path):
                with io.open(path, "rb") as f:
                    text, encoding = decode(f.read())
                return text.replace("\r\n", "\n"), encoding, True, True
            raise
        text, encoding = decode(raw)
        error = re.search(r"<error>(.*?)</error>", text, re.S)
        m = re.search(
            r'<file filename="([^"]*)" writable="(\d)">\s*<!\[CDATA\[(.*)\]\]>\s*</file>',
            text,
            re.S)
        if not m:
            raise OscamError("api", plain(error.group(1)) if error else "")
        content = m.group(3).replace("]]]]><![CDATA[>", "]]>")
        head = re.search(r'<oscam[^>]* readonly="(\d)"', text)
        if head:
            self.readonly = head.group(1) == "1"
            # some versions say writable="0" although they are not read only:
            # writeFile finds out by itself
            writable = not self.readonly and (m.group(2) == "1" or dict(FILES).get(name, False))
        else:
            writable = m.group(2) == "1"
        if m.group(1) == "null":
            raise OscamError("nofile", name)
        exists = content.strip() != "File does not exist or no file selected!"
        return content if exists else u"", encoding, exists, writable

    def writeFile(self, name, text, encoding="utf-8"):
        """keeps a backup, saves, then reads the file again to be sure it was written.
        Returns how it was saved: api, direct (too large for a request) or offline"""
        self.confdir = None  # another OSCam may be running now
        self.folder()
        old, unused, exists, writable = self.readFile(name)
        if not writable:
            raise OscamError("readonly")
        if exists:
            self.backup(name, old)
        data = text.encode(encoding, "replace")
        body = urlencode([("part", "files"), ("file", name),
                         ("action", "Save"), ("filecontent", data)]).encode("ascii")
        how = "api"
        path = self.localPath(name)
        if len(body) > MAXPOST:
            if not path or not os.path.isfile(path):
                raise OscamError("toolarge", name)
            self.writeLocal(path, data)
            how = "direct"
        else:
            try:
                self.post(body)
            except OscamError as err:
                if err.code != "offline" or not path or not os.path.isfile(
                        path):
                    raise
                self.writeLocal(path, data)
                how = "offline"
        if self.readFile(name)[0].rstrip() != text.rstrip():
            # accepted but not written: on this receiver the file is saved directly
            if how != "api" or not path or not os.path.isdir(os.path.dirname(path)):
                raise OscamError("notsaved", name)
            self.writeLocal(path, data)
            how = "direct"
            if self.readFile(name)[0].rstrip() != text.rstrip():
                raise OscamError("notsaved", name)
        return how

    def post(self, body):
        try:
            with self.lock:
                answer = self.opener.open(
                    Request(
                        self.base +
                        "/oscamapi.html",
                        body),
                    timeout=self.timeout)
                answer.read()
                answer.close()
        except HTTPError as err:
            raise OscamError({401: "auth", 403: "forbidden"}.get(
                err.code, "http"), str(err.code))
        except Exception as err:
            raise OscamError("offline", str(getattr(err, "reason", err)))

    def writeLocal(self, path, data):
        path = os.path.realpath(path)
        tmp = path + ".tmp"
        mode = os.stat(path).st_mode & 0o777 if os.path.isfile(path) else 0o644
        with io.open(tmp, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp, mode)
        os.rename(tmp, path)

    def backupDir(self):
        name = re.sub(r"[^A-Za-z0-9_.-]", "_", "%s_%s" %
                      (self.server.serverIP, self.server.serverPort))
        return os.path.join(DATADIR, "backup", name)

    def backup(self, name, text):
        folder = self.backupDir()
        if not os.path.isdir(folder):
            os.makedirs(folder, 0o700)
        stamp = time.strftime("%Y%m%d-%H%M%S")
        path = os.path.join(folder, "%s.%s" % (name, stamp))
        with io.open(path, "w", encoding="utf-8") as f:
            f.write(text)
        os.chmod(path, 0o600)
        for old in self.backups(name)[BACKUPS:]:
            os.remove(old)

    def backups(self, name):
        folder = self.backupDir()
        if not os.path.isdir(folder):
            return []
        found = [
            x for x in os.listdir(folder) if re.match(
                re.escape(name) +
                r"\.\d{8}-\d{6}$",
                x)]
        return [os.path.join(folder, x) for x in sorted(found, reverse=True)]


def xmlText(node):
    return u"".join(
        x.data for x in node.childNodes if x.nodeType in (
            x.TEXT_NODE,
            x.CDATA_SECTION_NODE)).strip()
