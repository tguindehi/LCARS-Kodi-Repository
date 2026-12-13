# LCARS for Kodi 22

[Installation and repository ZIP](https://tguindehi.github.io/LCARS-Kodi-Repository/) · [Download individual packages](https://github.com/tguindehi/LCARS-Kodi-Repository/releases/tag/v0.90.0)

This is the preview channel. Install the skin on Kodi 22. The sounds, stardate service and screensaver are optional.

## 0.90.0

- Klingon, Romulan and Vulcan join the Cardassian, Borg and Enterprise TOS Home layouts. Choose horizontal or vertical navigation independently.
- Matching Home layouts are now the default where available. Select Classic LCARS again if an earlier preference was lost during upgrade.
- Choose live instruments with optional values, decorative lights or no instruments.
- Submenu focus trails cross the middle of the control. Guide waveforms have dedicated space beside the channel logo.

## Verify and rebuild

The release ZIPs include the runtime XML, Python and assets. See `release.json` for the versions and SHA-256 hashes. With Python 3.9 or newer, run `python assemble.py` in a clean checkout to verify and build the site in `site/`. To use local release ZIPs, pass the directory containing the five files as the first argument.

## Credits

Based on [Confluence](https://github.com/xbmc/skin.confluence) by Jezz_X and Team Kodi. Skin code and repository scripts are GPL-2.0-only. Original console art and sound design by LCARS contributors are [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). See the packages for licence texts, upstream credits and font terms.

An independent fan project, unaffiliated with Kodi and the owners of Star Trek.

