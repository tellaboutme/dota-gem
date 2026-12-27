<p align="center"><img src=".github/cover.webp" alt="Gem: a Dota 2 panel with the players of the match and the skins page"></p>

<p align="center"><a href="README.md">Русский</a> · <b>English</b></p>

<p align="center">
  <a href="https://github.com/tellaboutme/dota-gem/releases/latest"><img alt="Latest version" src="https://img.shields.io/github/v/release/tellaboutme/dota-gem?label=version&color=8b6cff"></a>
  <a href="https://github.com/tellaboutme/dota-gem/actions/workflows/check.yml"><img alt="Checks" src="https://img.shields.io/github/actions/workflow/status/tellaboutme/dota-gem/check.yml?label=checks"></a>
  <a href="LICENSE"><img alt="MIT" src="https://img.shields.io/badge/license-MIT-555"></a>
</p>

Gem shows you, inside Dota, who you are playing with, whom to pick and what to build. It also dresses any hero in any skins, and only you see them.

**[Download for Windows](https://github.com/tellaboutme/dota-gem/releases/latest/download/Gem-Setup.exe)** · [macOS and Linux](#install)

The pictures show the Russian version; English is one click away in the settings.

## What you get

### The players of the match

All ten players as soon as the picks begin: rank, win rate, favourite heroes, games on the hero they picked, and who is in a party with whom. Click a player for their statistics over 7, 30 or 180 days.

<p align="center"><img src=".github/match.webp" width="850" alt="The current match: allies and enemies with win rates and favourite heroes"></p>

<details>
<summary>The page of a player</summary>
<p align="center"><img src=".github/player.webp" width="850" alt="A player: win rate, last 20 games, heroes and roles"></p>
</details>

### Picks and builds

While you pick, Gem suggests heroes for your position: how good each one is against the enemies and with your team. In the shop it shows a build by the minute: items, skills, talents and what to buy against these enemies.

<p align="center"><img src=".github/draft-and-builds.webp" width="700" alt="Pick suggestions on the left, a Void Spirit build by the minute on the right"></p>

### Skins

Any item for any hero, sets, gems. Couriers, wards, cursors, towers, creeps, Roshan, teleport and blink too. Try them on a live model, press Apply and play. Only you see them, and they do not appear in your inventory.

<p align="center"><img src=".github/skins.webp" alt="Trying a staff on Witch Doctor, and choosing a courier"></p>

### The LowPoly map

Faceted trees, ground and rocks. One switch in the settings, from the next match on.

<p align="center"><img src=".github/map.webp" alt="The same place on the usual map and on LowPoly"></p>

### Your own look

Nine themes and one of your own, accent, font, size, Russian and English. There is also a bar with FPS, ping and hardware load, your own main menu background, and New Year lights.

<p align="center"><img src=".github/themes.webp" alt="Eight of the themes"></p>

## Install

Close Dota first. Leave Steam open: the installer restarts it to write the launch options. It finds Steam and Dota in any library. The download is 70 to 80 MB.

**Windows**

Download and run [Gem-Setup.exe](https://github.com/tellaboutme/dota-gem/releases/latest/download/Gem-Setup.exe).

> [!NOTE]
> The file has no paid signature, so Windows may warn about an unknown publisher. Press "More info", then "Run anyway".

**macOS and Linux**

```sh
curl -fsSL https://raw.githubusercontent.com/tellaboutme/dota-gem/main/install.sh | bash
```

Then start Dota from Steam as usual. The panel opens with <kbd>Insert</kbd> (<kbd>]</kbd> on a Mac) or with the Gem button in the main menu. To change the key, click it in the settings and press a new one.

## Updates

When a new version is out, a dot appears on the gear in the panel, and an Update button in the settings. Only what has changed is downloaded, and it goes in once you close Dota. Your skins and settings stay. If the new version does not start, the old one comes back.

After a big Dota patch the panels may switch themselves off so as not to break the menu. When a version that fits is out, Gem asks whether to install it.

## Uninstall

- **Windows:** Settings → Apps → Gem for Dota 2.
- **macOS and Linux:**
  ```sh
  curl -fsSL https://raw.githubusercontent.com/tellaboutme/dota-gem/main/install.sh | bash -s uninstall
  ```

Dota's files and launch options become what they were.

## Is it safe

> [!IMPORTANT]
> This is an unofficial mod. Valve has not approved it and may change its rules at any time, so you use it at your own risk.

**Gem reads and draws.** The only button it can press is Accept, and only when you have switched auto accept on in the settings (it is off by default). It does not read the game's memory and does not get round private profiles.

**What it changes**

- Puts its files into a separate language folder (`game/dota_dutch` or the folder of your language) and a Game State Integration config into `cfg`.
- Adds `-language` and `-gamestateintegration` to the launch options in Steam.
- Replaces the item guides, and puts the old ones back when removed.
- Adds hero grids named "D2PT …" to yours. Your own stay, and these leave with Gem.

**What goes to the internet**

Account numbers of the players in your match go to OpenDota, for the statistics. Builds and picks come from Dota2ProTracker. Nothing is sent to the author of Gem.

## For developers

| Folder | What is there |
|---|---|
| `app/` | installer, updates, releases |
| `panel/` | the panel, the bar over the game, the skins |
| `shop/`, `draft/` | builds in the shop, the pick helper |
| `lowpoly/` | the LowPoly map |

A release is built on Linux with Dota and [Minify](https://github.com/Egezenn/dota2-minify) installed:

```sh
app/release.py build      # build
app/local.sh              # run its whole life in a sealed sandbox
app/release.py publish 1.2.3 "Что нового" "What is new"
```

Every release is signed with Ed25519, and an update without a valid signature is not installed. GitHub checks installing, updating and removing on Windows, macOS and Linux.

---

<sub>The nicknames in the pictures are made up. The code is under the [MIT](LICENSE) licence. Dota 2, its heroes, models and pictures belong to Valve. This project is not connected with Valve, OpenDota or Dota2ProTracker.</sub>
