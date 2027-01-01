# -*- coding: utf-8 -*-
# Talks to the OSCam web interface. No enigma2 imports here, so it can be
# tested alone.

import glob
import io
import json
import os
import re
import socket
import ssl
import time
import xml.dom.minidom
from threading import RLock

from . import privacy, process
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
STARTCAM = "/etc/startcam.sh"  # tvManager: the cam it starts at boot
CLIST = "/etc/clist.list"  # tvManager: its active cam
SOFTCAM = "/etc/init.d/softcam"  # the softcam chosen in the image
# where the images and the softcam managers keep the scripts and the programs
SCRIPTDIRS = ("/etc/init.d", "/usr/camscript", "/usr/script", "/etc/cam.d", "/usr/emuscript")
PROGRAMDIRS = ("/usr/bin", "/usr/softcams", "/usr/local/bin", "/var/bin", "/usr/emu", "/var/emu", "/usr/bin/cam")
VERSIONGLOB = "/tmp/*/oscam.version"
DECLAREDPORTS = {}  # pid -> port written in oscam.version
NOWEBIF = set()  # folders whose OSCam was built without web interface
LIVEPORTS = {}  # folder -> port on which its OSCam really answers
PROBED = {}  # (pid, port) -> "yes" for a web interface of OSCam, or the attempts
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
    names = list(VERSIONFILES) + glob.glob(VERSIONGLOB) + glob.glob(VERSIONGLOB.replace("*", ".*"))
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
        pid = int(pid.group(1)) if pid else 0
        port = re.search(r"^WebifPort:[ \t]*(\d+)", text, re.M)
        if pid and port:
            DECLAREDPORTS[pid] = int(port.group(1))
        built = re.search(r"^Web interface support:[ \t]*(\w+)", text, re.M)
        (NOWEBIF.add if built and built.group(1) == "no" else NOWEBIF.discard)(folder)
        if folder and (os.path.isfile(os.path.join(folder, "oscam.conf")) or
                       pid and os.path.isdir(folder) and process.parent(pid)):
            found.append((when, folder, pid))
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
        return 8888  # what OSCam uses when it finds no oscam.conf
    return int(num((section.get("httpport") if section else "") or 0))


def isWebif(port):
    """does OSCam answer on this port? Without login it refuses, with its own words"""
    try:
        s = socket.create_connection(("127.0.0.1", port), 2)
        try:
            s.settimeout(2)
            s.sendall(b"GET /oscamapi.json?part=status HTTP/1.1\r\nHost: 127.0.0.1\r\nConnection: close\r\n\r\n")
            answer = b""
            while len(answer) < 2000:
                part = s.recv(2000)
                if not part:
                    break
                answer += part
        finally:
            s.close()
    except (IOError, OSError):
        return False
    answer = answer.lower()
    return answer.startswith(b"http/") and (b"oscam" in answer or b"forbidden" in answer)


def livePort(folder, group, used):
    """the port of the web interface: the one of oscam.conf if the process really
    listens there, then the one of oscam.version, then the one that answers"""
    port = webPort(folder)
    if used is None or port in used:
        return port, True
    for pid in group:
        if DECLAREDPORTS.get(pid) in used:
            return DECLAREDPORTS[pid], True
    # few times only: the other ports belong to its protocols, which do not like it
    for other in sorted(used, key=lambda x: (x not in (8888, 8081, 8080, 83, 88), x))[:8]:
        key = (group[0], other)
        if PROBED.get(key, 0) in (0, 1):
            PROBED[key] = "yes" if isWebif(other) else PROBED.get(key, 0) + 1
        if PROBED[key] == "yes":
            return other, True
    return port, False


def instances():
    """every OSCam that is running here: folder, pid, port and "web", False when
    its web interface does not answer. First the ones that answer, then the
    last started"""
    found = process.running()
    declared = versionFiles()
    result = []
    unknown = []

    def add(folder, pid, used):
        folder = folder.rstrip("/") or "/"
        port, web = livePort(folder, process.family(pid, found), used)
        if web and port:
            LIVEPORTS[folder] = port
        result.append({"folder": folder, "pid": pid, "port": port, "web": web,
                       "ports": sorted(used or [])})

    for pid in process.roots(found):
        group = process.family(pid, found)
        used = process.ports(group)
        folder = process.option(found[pid], "-c", "--config-dir")
        if not folder:
            folder = next((d for d, p in declared if p in group), None)
        if folder and os.path.isdir(folder):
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
    # OSCam deletes oscam.version when it stops
    last = commands().get("last") or ""
    if os.path.isfile(os.path.join(last, "oscam.conf")):
        return last
    for folder, unused in versionFiles():
        return folder
    return next(iter(usualDirs()), None)


def declaredDir(text):
    m = re.search(r"^ConfigDir:[ \t]*(\S.*?)[ \t]*$", text, re.M)
    return (m.group(1).rstrip("/") or "/") if m else None


def commands():
    """folder -> how the OSCam of that folder was started the last time"""
    try:
        with io.open(os.path.join(DATADIR, "commands.json"), encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (IOError, OSError, ValueError):
        return {}


def rememberCommands():
    """called while OSCam runs, so that it can be started again the same way"""
    found = process.running()
    old = commands()
    new = dict(old)
    active = None
    for x in instances():
        args = found.get(x["pid"])
        path = process.program(x["pid"], args) if args else ""
        if x["web"] and path.startswith("/") and os.path.isfile(path):
            new[x["folder"]] = {"path": path, "args": args[1:]}
            if active is None:
                active = new["last"] = x["folder"]
    if new != old:
        try:
            if not os.path.isdir(DATADIR):
                os.makedirs(DATADIR)
            name = os.path.join(DATADIR, "commands.json")
            with io.open(name, "w", encoding="utf-8") as f:
                f.write(u"%s" % json.dumps(new, indent=1, sort_keys=True))
            os.chmod(name, 0o600)
        except (IOError, OSError) as err:
            print("[OscamManager] commands not saved:", err)


def startCommand(folder, image=True):
    """program and arguments that start the OSCam of this folder, None if unknown.
    image: also the softcam chosen in the image, whose folder is not known"""
    known = commands().get(folder) or {}
    path, args = known.get("path", ""), known.get("args", [])
    if os.path.basename(path).lower().startswith(process.NAMES) and os.access(path, os.X_OK) and isinstance(args, list):
        script = imageScript(folder, path)
        if script:
            return script, ["start"]
        return path, [u"%s" % x for x in args]
    if image and os.path.islink(SOFTCAM) and os.access(SOFTCAM, os.X_OK):
        name = os.path.basename(os.readlink(SOFTCAM)).lower().replace("softcam.", "")
        if name.startswith(process.NAMES):
            return SOFTCAM, ["start"]
    return None


def startScript(path):
    """(text, word that starts it) of a script of OSCam, two empty strings when
    it is something else"""
    try:
        if os.path.getsize(path) > 65536:
            return "", ""
        with io.open(path, encoding="utf-8", errors="ignore") as f:
            text = f.read()
    except (IOError, OSError):
        return "", ""
    # cam_up: the scripts of /usr/camscript, for tvManager and similar
    word = next((x for x in ("cam_up", "cam_startup", "start") if re.search(
        r"(?<![\w-])%s[\"']?\s*(\|[^)\n]*)?\)|=\s*[\"']?%s[\"']?\s*(\]|;|&&|$)" % (x, x), text, re.M)), "")
    if not text.startswith("#!") or not word:
        return "", ""
    # the scripts of the other softcams name OSCam too, but only to stop it
    lines = [x for x in text.split("\n") if "oscam" in x.lower() and not re.search(
        r"^\s*(#|echo|rm\b)|kill|pidof|\bps\b", x)]
    return (text, word) if lines else ("", "")


def imageScript(folder, path=""):
    """the script of the softcam manager of the image that starts this OSCam"""
    names = [x for x in sorted(glob.glob(SOFTCAM + ".*")) if os.path.isfile(x) and os.access(x, os.X_OK)]
    texts = [(x, startScript(x)[0]) for x in names]
    for wanted in (folder, path):
        if wanted:
            # the same program with another folder is another OSCam
            found = [x for x, text in texts if re.search(re.escape(wanted) + r"/?(?![\w./-])", text) and (
                wanted == folder or not re.search(r"(\s-b?c\s*|--config-dir[ =]|/tuxbox/)", text))]
            if len(found) == 1:
                return found[0]
    return None


def selectScript(path):
    """the image shows, and starts at boot, the script to which this link points"""
    if not path.startswith(SOFTCAM + ".") or os.path.exists(SOFTCAM) and not os.path.islink(SOFTCAM):
        return
    try:
        if os.path.islink(SOFTCAM):
            if os.path.realpath(SOFTCAM) == os.path.realpath(path):
                return
            os.remove(SOFTCAM)
        os.symlink(path, SOFTCAM)
    except OSError as err:
        print("[OscamManager] softcam of the image not changed:", err)


def bootConflict():
    """(script of the image, cam of tvManager) when both start an OSCam at boot:
    the second one finds the port taken and stays without web interface"""
    if not os.path.islink(SOFTCAM) or not startScript(os.path.realpath(SOFTCAM))[0]:
        return None
    try:
        with io.open(STARTCAM, encoding="utf-8", errors="ignore") as f:
            m = re.search(r"^\s*[^#\s].*?([^/\s]*)\.sh\s+cam_(?:up|startup)", f.read(), re.M)
    except (IOError, OSError):
        return None
    if not m or "oscam" not in m.group(1).lower():
        return None
    return os.path.basename(os.path.realpath(SOFTCAM)), m.group(1)


def onlyAtBoot(image):
    """leaves one of the two at boot. image: the one of the softcam manager"""
    if image:  # what tvManager does when its cam is stopped
        os.remove(STARTCAM)
        if os.path.isfile(CLIST):
            io.open(CLIST, "w").close()
    else:
        none = SOFTCAM + ".None"
        os.remove(SOFTCAM)
        if os.path.exists(none):
            os.symlink(none, SOFTCAM)


def webifProblem(folder):
    """why the OSCam of this folder does not open its web interface: "build",
    "port", "login", or empty when the configuration is right"""
    if folder in NOWEBIF:
        return "build"
    try:
        with io.open(os.path.join(folder, "oscam.conf"), "rb") as f:
            section = ConfFile(decode(f.read())[0]).section("webif")
    except (IOError, OSError):
        return ""
    if not section or not webPort(folder):
        return "port"
    # the recent ones refuse a user without password, and a password without user
    if bool(section.get("httpuser")) != bool(section.get("httppwd")):
        return "login"
    return ""


def webifReason(folder):
    """what OSCam wrote in its log file about its web interface, empty if nothing"""
    try:
        with io.open(os.path.join(folder, "oscam.conf"), "rb") as f:
            section = ConfFile(decode(f.read())[0]).section("global")
        names = ((section.get("logfile") if section else "") or "").split(";")
        for name in names:
            name = name.strip()
            if not name.startswith("/") or not os.path.isfile(name):
                continue
            with io.open(name, "rb") as f:
                f.seek(max(0, os.path.getsize(name) - 200000))
                lines = [x for x in decode(f.read())[0].split("\n") if "HTTP Server" in x]
            if lines:
                return lines[-1].strip()
    except (IOError, OSError):
        pass
    return ""


def silent():
    """the OSCam that is running without web interface, when it is the only one"""
    found = instances()
    return found[0] if len(found) == 1 and not found[0]["web"] else None


def ways(folder, only=False):
    """(text, command) of everything found here that could start OSCam, for the
    user to choose. only: just what certainly uses this folder"""
    result = []
    if not only:
        for other in sorted(commands()):
            if other.startswith("/") and other != folder and startCommand(other, False):
                result.append(("OSCam   " + other, startCommand(other, False)))
    seen = set()
    for base in SCRIPTDIRS:
        for path in sorted(glob.glob(os.path.join(base, "*"))):
            real = os.path.realpath(path)
            if real in seen or not os.path.isfile(real):
                continue
            seen.add(real)
            text, word = startScript(real)
            if text and (not only or re.search(re.escape(folder) + r"/?(?![\w./-])", text)):
                command = (path, [word]) if os.access(path, os.X_OK) else ("/bin/sh", [path, word])
                result.append((path, command))
    for base in PROGRAMDIRS if folder else ():
        for path in sorted(glob.glob(os.path.join(base, "*"))):
            real = os.path.realpath(path)
            if real in seen or not os.path.basename(path).lower().startswith("oscam") or not (
                    os.path.isfile(real) and os.access(path, os.X_OK)):
                continue
            seen.add(real)
            try:
                with io.open(real, "rb") as f:
                    if f.read(4) != b"\x7fELF":
                        continue
            except (IOError, OSError):
                continue
            result.append(("%s -c %s" % (path, folder), (path, ["-b", "-c", folder])))
    return result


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
            if reader or c.get("type") in ("c", "m"):
                privacy.learn("reader" if reader else "user", c["name"])
                privacy.learn("host", c.get("connection", {}).get("ip"))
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
            privacy.learn("user", node.getAttribute("name"))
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
            privacy.learn("reader", r["name"])
            privacy.learn("host", plain(r.get("ip")))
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
            privacy.learn("user", e.getAttribute("user"))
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

    def learnNames(self):
        """the names that are only in the files, once for every server"""
        if not privacy.ON[0] or getattr(self, "learned", False):
            return
        for name, section, option, kind in (("oscam.user", "account", "user", "user"),
                                            ("oscam.server", "reader", "label", "reader")):
            try:
                sections = ConfFile(self.readFile(name)[0]).all(section)
            except OscamError:
                continue
            for s in sections:
                privacy.learn(kind, s.get(option))
                privacy.learn("host", (s.get("device") or s.get("hostname") or "").split(",")[0])
        self.learned = True

    def start(self, folder=None, command=None):
        """starts the OSCam of this receiver and waits for its web interface"""
        if process.roots(process.running()):
            raise OscamError("running", "\n".join("%s (PID %d): %s" % (
                x["folder"], x["pid"], ", ".join(str(p) for p in x["ports"]) or "-") for x in instances()))
        command = command or startCommand(folder or getattr(self.server, "folder", None) or configDir(), not folder)
        if not command:
            raise OscamError("nocommand")
        selectScript(command[0])
        process.launch(*command)
        self.waitWebif(folder)

    def revive(self, pid, folder=None, password=None):
        """starts again an OSCam that has no web interface: it does not try again
        by itself when the port was taken while it was starting. First corrects
        what webifProblem found; password: empty to open it without login"""
        problem = webifProblem(folder) if folder else ""
        if problem in ("port", "login"):
            path = os.path.join(folder, "oscam.conf")
            with io.open(path, "rb") as f:
                text, encoding = decode(f.read())
            self.backup("oscam.conf", text)
            conf = ConfFile(text)
            section = conf.section("webif") or conf.add("webif")
            if problem == "port":
                section.set("httpport", "8888")
            if password:
                section.set("httpuser", section.get("httpuser") or "root")
                section.set("httppwd", password)
            elif bool(section.get("httpuser")) != bool(section.get("httppwd")):
                section.remove("httpuser")
                section.remove("httppwd")
            self.writeLocal(path, conf.dump().encode(encoding, "replace"))
        if not process.restart(pid):
            raise OscamError("notstarted")
        self.waitWebif(None)

    def waitWebif(self, folder):
        for unused in range(25):
            time.sleep(1)
            try:
                self.json("status")
                return
            except OscamError as err:
                if err.code != "offline":  # it answers: started
                    return
            if not folder and any(x["web"] for x in instances()):
                return  # with another folder, so on another port
        active = [x["folder"] for x in instances()]
        raise OscamError("notstarted", ("\n" + webifReason(active[0])).rstrip() if active else "")

    def shutdown(self, action):
        if self.isLocal():
            rememberCommands()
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
