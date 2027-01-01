# -*- coding: utf-8 -*-
# ===============================================================================
# OscamManager by Lululla
#
# This is free software; you can redistribute it and/or modify it under
# the terms of the GNU General Public License as published by the Free
# Software Foundation; either version 3, or (at your option) any later
# version.
# ===============================================================================

from os import environ as os_environ
import gettext

from Components.Language import language
from Tools.Directories import resolveFilename, SCOPE_PLUGINS

__version__ = "1.3.1"
HOMEPAGE = "https://github.com/OwnerPlugins/OscamManager"
PluginLanguageDomain = "OscamManager"
PluginLanguagePath = "Extensions/OscamManager/locale"


def localeInit():
    os_environ["LANGUAGE"] = language.getLanguage()[
        :2]  # gettext needs it, not every image sets it
    gettext.bindtextdomain(
        PluginLanguageDomain,
        resolveFilename(
            SCOPE_PLUGINS,
            PluginLanguagePath))


def _(txt):
    if not txt:
        return ""
    t = gettext.dgettext(PluginLanguageDomain, txt)
    return t if t != txt else gettext.gettext(txt)


localeInit()
language.addCallback(localeInit)
