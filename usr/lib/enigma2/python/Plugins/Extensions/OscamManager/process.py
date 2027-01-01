# -*- coding: utf-8 -*-
# Finds, stops and starts the OSCam of this receiver. Stopping is needed only when
# its web interface is read only and therefore refuses to restart it.
# No enigma2 imports here, so it can be tested alone.

import io
import os
import signal
import subprocess
import time

NAMES = ("oscam", "ncam")


def arguments(pid):
    try:
        with io.open("/proc/%d/cmdline" % pid, "rb") as f:
            args = f.read().decode("utf-8", "ignore").split(u"\0")
    except (IOError, OSError):
        return []
    return args[:-1] if args and not args[-1] else args


def parent(pid):
    """0 when the process is gone or a zombie"""
    try:
        with io.open("/proc/%d/stat" % pid, encoding="utf-8", errors="ignore") as f:
            state, ppid = f.read().rsplit(")", 1)[1].split()[:2]
    except (IOError, OSError, ValueError, IndexError):
        return 0
    return 0 if state in "ZX" else int(ppid)


def running():
    """pid -> arguments of every OSCam process"""
    found = {}
    for name in os.listdir("/proc") if os.path.isdir("/proc") else []:
        if name.isdigit():
            args = arguments(int(name))
            if args and os.path.basename(args[0]).lower().startswith(
                    NAMES) and parent(int(name)):
                found[int(name)] = args
    return found


def roots(found):
    """OSCam has a control process and a working one: only the first counts"""
    return [pid for pid in found if parent(pid) not in found]


def program(pid, args):
    try:
        path = os.readlink("/proc/%d/exe" % pid).replace(" (deleted)", "")
        if os.path.basename(path).lower().startswith(NAMES) and os.path.isfile(path):
            return path
    except OSError:
        pass
    return args[0]


def started(pid):
    """moment of the start, only to compare two processes"""
    try:
        with io.open("/proc/%d/stat" % pid, encoding="utf-8", errors="ignore") as f:
            return int(f.read().rsplit(")", 1)[1].split()[19])
    except (IOError, OSError, ValueError, IndexError):
        return 0


def option(args, short, name):
    """value of -c folder, -cfolder, --config-dir folder or --config-dir=folder"""
    for i, arg in enumerate(args):
        if arg in (short, name):
            return args[i + 1] if i + 1 < len(args) else None
        if arg.startswith(name + "="):
            return arg.split("=", 1)[1]
        if arg.startswith(short) and len(arg) > 2:
            return arg[2:]
    return None


def family(main, found):
    """the process and everything it started"""
    result = [main]
    for pid in sorted(found, key=started):
        if pid not in result and parent(pid) in result:
            result.append(pid)
    return result


def ports(pids):
    """TCP ports on which these processes answer, None if it cannot be known"""
    listening = {}
    known = False
    for name in ("/proc/net/tcp", "/proc/net/tcp6"):
        try:
            with io.open(name, encoding="ascii", errors="ignore") as f:
                rows = f.read().splitlines()[1:]
        except (IOError, OSError):
            continue
        known = True
        for row in rows:
            v = row.split()
            if len(v) > 9 and v[3] == "0A":
                listening["socket:[%s]" % v[9]] = int(v[1].rsplit(":", 1)[1], 16)
    result = set()
    readable = False
    for pid in pids:
        folder = "/proc/%d/fd" % pid
        try:
            names = os.listdir(folder)
        except OSError:
            continue
        readable = True
        for name in names:
            try:
                port = listening.get(os.readlink(os.path.join(folder, name)))
            except OSError:
                continue
            if port:
                result.add(port)
    return result if known and readable else None


def launch(path, args):
    """through a shell, so it does not stay a child of enigma2"""
    with io.open(os.devnull, "r+b") as null:
        subprocess.call(["/bin/sh", "-c", 'cd /; p="$0"; "$p" "$@" &', path] + args,
                        stdin=null, stdout=null, stderr=null, close_fds=True, start_new_session=True)


def restart(main, wait=20):
    """main is the first process of one OSCam: the others are not touched.
    True when it is running again with the same command line"""
    found = running()
    if main not in roots(found):
        return False
    args = found[main]
    path = program(main, args)
    group = family(main, found)
    for number, seconds in ((signal.SIGTERM, wait), (signal.SIGKILL, 3)):
        for pid in [main] if number == signal.SIGTERM else group:
            try:
                os.kill(pid, number)
            except OSError:
                pass
        end = time.time() + seconds
        while time.time() < end and any(parent(pid) for pid in group):
            time.sleep(0.2)
        if not any(parent(pid) for pid in group):
            break
    time.sleep(1.5)
    if args not in running().values():  # some images start it again by themselves
        launch(path, args[1:])
        time.sleep(1.5)
    return any(x[1:] == args[1:] for x in running().values())
