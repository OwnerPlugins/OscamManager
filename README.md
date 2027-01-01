<h1 align="center">📡 OscamManager for Enigma2

![Version](https://img.shields.io/badge/version-1.3.1-blue)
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

## ✨ Features

- **Clients**: channel, ECM time, chart of the last ECMs, disconnect
- **Users and readers**: create, edit, enable, disable, delete, statistics
- **Card entitlements**, failban, system, restart and shutdown
- **Live log**: band at the bottom or full screen, pause, filter, debug level
- **Configuration**: forms for oscam.conf, oscam.server, oscam.user and oscam.services; comments and unknown options are kept
- **Files** line by line, with a backup before every save (the last 5)
- **Templates**, also loaded from any folder of the receiver
- **Guide** in the plugin; the HELP key explains the screen or the selected option
- More servers: also the OSCam of another receiver, and all the ones installed on this one
- **Start** OSCam when it is stopped, in the same way as the last time
- **Web interface closed**: says why, corrects `oscam.conf` and starts OSCam again
- **Hide names and addresses** on the screen, for pictures to publish
- **Updates**: once a day the plugin looks for a new version and asks before installing it

## 🛠️ Installation

```bash
wget -q --no-check-certificate https://raw.githubusercontent.com/OwnerPlugins/OscamManager/main/installer.sh -O - | /bin/sh
```

A Python 3 image is needed. OSCam must already be installed, with its web interface on.

## ⚙️ How it finds OSCam

Folder, port and password are read from the OSCam of the receiver: usually there is nothing to set. If it is not found: MENU, Plugin settings, OSCam folder.
With more than one OSCam, the plugin follows the one that answers; **Servers** shows them all: running, stopped or without web interface.
To change something, `httpreadonly` in oscam.conf must be 0: if it is not, the plugin offers to change it.

## 📸 Screen by screen

The pictures use sample data.

<table>
<tr>
<td width="280"><a href="screen/home.jpg"><img src="screen/home.jpg" width="260" alt="Main menu"></a></td>
<td valign="top">
<h3>Main menu</h3>
<p>At the top: ECMs answered, average time, clients and uptime. Below, everything OSCam can do, with the current numbers on the right.</p>
<ul>
<li><b>OK</b> opens the selected line</li>
<li><b>Red</b> restarts OSCam, <b>green</b> opens the log, <b>yellow</b> the readers, <b>blue</b> the servers</li>
<li><b>MENU</b>: plugin settings and about</li>
</ul>
</td>
</tr>
<tr>
<td width="280"><a href="screen/clients.jpg"><img src="screen/clients.jpg" width="260" alt="Connected clients"></a></td>
<td valign="top">
<h3>Connected clients</h3>
<p>Who is connected, the channel and how fast the card answers. Green is watching, yellow is idle.</p>
<ul>
<li><b>OK</b> opens the details of the client</li>
<li><b>Red</b> disconnects it</li>
<li><b>Green</b> opens its user, <b>yellow</b> the reader that answers, <b>blue</b> the log</li>
</ul>
</td>
</tr>
<tr>
<td width="280"><a href="screen/client.jpg"><img src="screen/client.jpg" width="260" alt="Client details"></a></td>
<td valign="top">
<h3>Client details</h3>
<p>The chart shows the last 20 ECMs: a slow answer stands out at once. Below, channel, provider, CAID, who answered and in how long.</p>
<ul>
<li>Useful when a channel freezes: compare <b>Answered by</b> and <b>ECM time</b></li>
</ul>
</td>
</tr>
<tr>
<td width="280"><a href="screen/readers.jpg"><img src="screen/readers.jpg" width="260" alt="Readers and cards"></a></td>
<td valign="top">
<h3>Readers and cards</h3>
<p>All the readers with their state: green is ready, red has a problem, grey is disabled.</p>
<ul>
<li><b>Red</b> enables or disables the reader</li>
<li><b>Green</b> shows the entitlements, <b>yellow</b> restarts the reader</li>
<li><b>Blue</b> creates a new one, also from a template</li>
</ul>
</td>
</tr>
<tr>
<td width="280"><a href="screen/reader.jpg"><img src="screen/reader.jpg" width="260" alt="Reader details"></a></td>
<td valign="top">
<h3>Reader details</h3>
<p>ECMs answered and failed, timeouts, and the EMMs written, skipped or blocked.</p>
<ul>
<li><b>Blue</b> edits the reader</li>
<li><b>MENU</b>: save as template, import keys from a file and other commands</li>
</ul>
</td>
</tr>
<tr>
<td width="280"><a href="screen/rights.jpg"><img src="screen/rights.jpg" width="260" alt="Card entitlements"></a></td>
<td valign="top">
<h3>Card entitlements</h3>
<p>First the card with its end date, then its packages, if it lists them. Yellow is about to expire.</p>
<ul>
<li><b>Green</b> reads the card again</li>
<li><b>Yellow</b> also shows the expired ones</li>
</ul>
</td>
</tr>
<tr>
<td width="280"><a href="screen/servers.jpg"><img src="screen/servers.jpg" width="260" alt="Servers"></a></td>
<td valign="top">
<h3>Servers</h3>
<p>Every OSCam installed on the receiver, with its folder: running, stopped or without web interface.</p>
<ul>
<li><b>OK</b> chooses the one to manage; automatic follows the one that answers</li>
<li><b>Green</b> adds the OSCam of another receiver, <b>blue</b> tests the connection</li>
</ul>
</td>
</tr>
<tr>
<td width="280"><a href="screen/config.jpg"><img src="screen/config.jpg" width="260" alt="OSCam configuration"></a></td>
<td valign="top">
<h3>OSCam configuration</h3>
<p>Every section of the OSCam files as a form. Comments and unknown options stay in the file.</p>
<ul>
<li><b>Left / right</b> change the value, <b>green</b> saves, <b>red</b> cancels, <b>blue</b> puts the default back</li>
<li><b>Files</b> opens them line by line; a backup is made before every save (the last 5)</li>
</ul>
</td>
</tr>
<tr>
<td width="280"><a href="screen/option.jpg"><img src="screen/option.jpg" width="260" alt="HELP on an option"></a></td>
<td valign="top">
<h3>HELP on an option</h3>
<p>Press <b>HELP</b> on any option: a short explanation, then the text of the OSCam manual.</p>
<ul>
<li>No need to look for the manual on the PC</li>
</ul>
</td>
</tr>
<tr>
<td width="280"><a href="screen/guide.jpg"><img src="screen/guide.jpg" width="260" alt="Guide"></a></td>
<td valign="top">
<h3>Guide</h3>
<p>The guide is inside the plugin, one page for each subject.</p>
<ul>
<li><b>HELP</b> opens the right page from every screen</li>
</ul>
</td>
</tr>
</table>

### Live log

A band at the bottom, so the channel stays visible, or the full screen. Green lines were answered, red ones were not.

<a href="screen/log.jpg"><img src="screen/log.jpg" width="800" alt="Live log"></a>

**Red** clears, **green** pauses, **yellow** sets the debug level, **blue** goes full screen. **OK** shows the whole line, **MENU** filters by text.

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
