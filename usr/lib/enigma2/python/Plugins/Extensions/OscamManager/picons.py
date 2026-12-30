# -*- coding: utf-8 -*-
# Picon lookup, taken from OscamStatus 1.4.1 by Pr2

import re

from Tools.Directories import fileExists
try:
    from Tools.Directories import sanitizeFilename
except ImportError:
    def sanitizeFilename(filename):
        return re.sub(r'[<>:"/\\|?*]', '', filename).rstrip('.')

try:
    from Components.Renderer.Picon import getPiconName
except ImportError:
    getPiconName = None

cache = {}


def picon(channelname):
    if channelname not in cache:
        if len(cache) > 500:
            cache.clear()
        cache[channelname] = getPicon(channelname)
    return cache[channelname]


def getPicon(channelname):
    # Use native Enigma2 picon resolver if a full service reference is passed
    if getPiconName and channelname and channelname.count(":") >= 3:
        pngname = getPiconName(channelname)
        if pngname and fileExists(pngname):
            return pngname

    # Search by Service Name Picon (UTF-8 SNP and classic ASCII SNP) across
    # standard Enigma2 directories
    searchPiconPaths = [
        '/usr/share/enigma2/picon/',
        '/media/hdd/picon/',
        '/media/usb/picon/',
        '/media/mmc/picon/',
        '/media/sd/picon/',
        '/media/sdcard/picon/',
        '/media/cf/picon/',
        '/picon/'
    ]
    if channelname and channelname != "n/a":
        # Strip OScam CAID@PROVID: prefix if present (e.g. "0500@060200:RTS Un
        # HD" -> "RTS Un HD")
        if ":" in channelname:
            channelname = channelname.split(":", 1)[1]
        # Strip bracketed tags like [V6] or [Viaccess]
        clean_name = re.sub(r'\[.*?\]', '', channelname).strip()

        # Build candidate names (full name, and name after "Provider - " if
        # present)
        candidates = [clean_name]
        if " - " in clean_name:
            candidates.append(clean_name.split(" - ", 1)[1].strip())

        for candidate in candidates:
            # 1. OpenPLi UTF-8 SNP format (preserves spaces, accents, and valid
            # symbols in lowercase)
            utf8_snp = sanitizeFilename(candidate.lower()).strip().rstrip('.')
            # 2. Classic ASCII SNP format (alphanumeric only)
            ascii_snp = re.sub(
                '[^a-z0-9]',
                '',
                candidate.replace(
                    '&',
                    'and').replace(
                    '+',
                    'plus').replace(
                    '*',
                    'star').lower())

            for name_variant in (utf8_snp, ascii_snp):
                if name_variant:
                    for picon_dir in searchPiconPaths:
                        pngname = picon_dir + name_variant + ".png"
                        if fileExists(pngname):
                            return pngname
                        elif len(name_variant) > 2 and name_variant.endswith('hd'):
                            pngname = picon_dir + \
                                name_variant[:-2].strip() + ".png"
                            if fileExists(pngname):
                                return pngname

    return ""
