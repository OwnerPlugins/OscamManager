<h1 align="center">📡 OscamManager for Enigma2

![Version](https://img.shields.io/badge/version-1.0-blue)
[![Enigma2](https://img.shields.io/badge/Enigma2-Plugin-ff6600.svg)](https://www.enigma2.net)
![Python](https://img.shields.io/badge/Python3-only-orange.svg)
![Skin](https://img.shields.io/badge/skin-HD%20%7C%20FHD-9cf)
[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](https://www.gnu.org/licenses/gpl-3.0)
</h1>

<p align="center">
  <a href="https://github.com/Belfagor2005">
    <img src="https://komarev.com/ghpvc/?username=Belfagor2005&label=Repository%20Views&color=blueviolet" alt="Visitors">
  </a>
</p>

<h3 align="center">☕ Do you like this plugin? Offer me a coffee!</h3>

<p align="center">
  <a href="https://ko-fi.com/lululla"><img src="https://img.shields.io/badge/_-Donate-red.svg?logo=githubsponsors&labelColor=555555&style=for-the-badge" alt="Donate via Ko-fi"></a>
  <a href="https://paypal.me/belfagor2005"><img src="https://img.shields.io/badge/_-Donate-green.svg?logo=githubsponsors&labelColor=555555&style=for-the-badge" alt="Donate via PayPal"></a>
</p>

---

**OscamManager** controls OSCam from the TV with the remote: what is connected, how the card answers, users, readers, log and configuration. The panel stays on one side, so the channel remains visible.

## 📸 Screens (sample data)

| **Main menu** | **Connected clients** | **Client, last ECM times** |
|:---:|:---:|:---:|
| <img src="screen/home.jpg" width="260"> | <img src="screen/clients.jpg" width="260"> | <img src="screen/client.jpg" width="260"> |
| **Readers and cards** | **Reader** | **Card entitlements** |
| <img src="screen/readers.jpg" width="260"> | <img src="screen/reader.jpg" width="260"> | <img src="screen/rights.jpg" width="260"> |
| **Configuration** | **HELP on an option** | **Guide** |
| <img src="screen/config.jpg" width="260"> | <img src="screen/option.jpg" width="260"> | <img src="screen/guide.jpg" width="260"> |

**Live log**

<img src="screen/log.jpg" width="800">

## ✨ Features

- **Clients**: channel, ECM time, chart of the last ECMs, disconnect
- **Users and readers**: create, edit, enable, disable, delete, statistics
- **Card entitlements**, failban, system, restart and shutdown
- **Live log**: band at the bottom or full screen, pause, filter, debug level
- **Configuration**: forms for oscam.conf, oscam.server, oscam.user and oscam.services; comments and unknown options are kept
- **Files** line by line, with a backup before every save (the last 5)
- **Templates** and import of long keys from a text file
- **Guide** in the plugin; the HELP key explains the screen or the selected option
- More servers: also the OSCam of another receiver

## 🛠️ Installation

```bash
wget -q --no-check-certificate https://raw.githubusercontent.com/Belfagor2005/OscamManager/main/installer.sh -O - | /bin/sh
```

A Python 3 image is needed. OSCam must already be installed, with its web interface on.

## ⚙️ How it finds OSCam

Folder, port and password are read from the OSCam of the receiver: usually there is nothing to set. If it is not found: MENU, Plugin settings, OSCam folder.
To change something, `httpreadonly` in oscam.conf must be 0.

## 📄 Templates

Yours go in `/etc/enigma2/oscammanager/templates`:

```ini
# name: My card
# description: shown in the list

[reader]
label    = my-card
protocol = internal
device   = /dev/sci0
```

**The plugin contains no keys and no servers.** Use it with your own card and respect the terms of your provider.

## 🙏 Credits

- **Pr2**: the idea, and the picon lookup
- **puhvogel, Pr2, lareq**: OscamStatus, from which the server list format comes
- **OSCam team**: OSCam, and the manual shown by the HELP key

## 📜 License

GNU GPL v3. No warranty.
