# A2Tools Atomic

A2Tools Atomic is a community build of [A2Tools DPS Meter](https://github.com/taengu/A2Tools-DPS-Meter) for AION 2 players on **Bazzite and Fedora Atomic Desktops (x86_64)**. You can install and update the meter without `rpm-ostree` or a reboot. Keep your existing Steam and Proton setup.

## Install

Switch to **Desktop Mode** and open a terminal from the applications menu. Run this command once as your regular user. You'll need Git and an administrator password.

```bash
git clone https://github.com/Natsui31/A2Tools-Atomic.git && \
  bash A2Tools-Atomic/scripts/bootstrap.sh Natsui31/A2Tools-Atomic
```

The installer downloads the latest signed release. Enter your password when the terminal asks, then approve the desktop prompt to finish installation.

## Permissions

The meter reads network traffic to calculate damage. Installation and updates require administrator approval to grant the active version of the meter the Linux `CAP_NET_RAW` capability. The meter itself runs under your regular user account.

## Play

Open **A2Tools Atomic** from the applications menu, then launch **AION 2** from Steam. Stay in Desktop Mode while playing so the overlay can appear above the game.

## Update

When an update is available, click the update button in the meter and approve the desktop prompt. The meter restarts automatically. You can leave the game running.

## About this project

A2Tools Atomic is an independent community build. The [A2Tools team](https://github.com/taengu/A2Tools-DPS-Meter) develops the meter and its combat analysis features. This project adapts installation and updates for Bazzite and Fedora Atomic Desktops.

In a release name such as `v2.1.25-atomic.1`, `2.1.25` is the A2Tools version and `atomic.1` is the first packaging revision for that version.

[Releases](https://github.com/Natsui31/A2Tools-Atomic/releases) · [Report an installation or update problem](https://github.com/Natsui31/A2Tools-Atomic/issues) · [GPLv3 license](LICENSE)
