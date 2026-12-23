<h1 align="center">klima</h1>

<p align="center">
  <strong>The weather, at home in your terminal.</strong><br>
  One command, one screen. No account, no API key.
</p>

<p align="center">
  <a href="https://github.com/csm903/klima/actions/workflows/ci.yml"><img src="https://github.com/csm903/klima/actions/workflows/ci.yml/badge.svg" alt="CI status"></a>
  <img src="https://img.shields.io/badge/python-3.12%2B-ffb000" alt="Python 3.12 or newer">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-GPLv3-ffb000" alt="GPLv3 license"></a>
</p>

<p align="center">
  <img src="docs/dashboard.png" width="820" alt="klima showing Sydney: 34 degrees and clear, rain likely from 13:00, a 24-hour chart and a 7-day forecast">
</p>

## Install

With [uv](https://docs.astral.sh/uv/):

```bash
uv tool install git+https://github.com/csm903/klima
klima Sydney
```

## What you get

- **The answer first.** "Rain likely from 13:00", then the numbers behind it.
- **Everything on one screen.** Now, the next 24 hours and the week fit in 80×24.
- **Keyboard all the way.** `s` finds a city, `/` lists every command.
- **Still there offline.** Your last forecast opens instantly, marked with its age.

<table>
  <tr>
    <td width="50%"><img src="docs/compare.png" alt="Reykjavik, New York, Tokyo and Sydney compared in aligned rows"></td>
    <td width="50%"><img src="docs/commands.png" alt="The command menu open above the prompt"></td>
  </tr>
  <tr>
    <td align="center"><strong>Compare</strong> up to five cities on one scale</td>
    <td align="center"><strong>Commands</strong> are one <code>/</code> away</td>
  </tr>
</table>

## Use

```bash
klima                               # search, or pick a recent city
klima "Portland, Maine"             # narrow by region or country
klima Reykjavik "New York" Tokyo    # compare
klima Lisbon --theme phosphor       # see below
```

Press `?` in the app for every key.

<p align="center">
  <img src="docs/phosphor.png" width="620" alt="Lisbon at night in the green phosphor theme">
</p>

<details>
<summary><strong>Settings</strong></summary>

`~/.config/klima/config.toml`, all optional:

```toml
theme = "amber"            # or phosphor, nord, gruvbox, textual-light, ...
units = "metric"           # or imperial
refresh_minutes = 30
locations = ["Berlin"]     # opened when you run klima on its own
```

</details>

<details>
<summary><strong>Under the hood</strong></summary>

Python and [Textual](https://textual.textualize.io/). Views are pure functions from data to styled text, and the charts, digits and weather art are drawn in-house. One table drives the keys, the `/` commands and the help screen. The tests include a screenshot of every screen, and CI requires 90% coverage.

</details>

## Contributing

Setup and checks are in [CONTRIBUTING.md](CONTRIBUTING.md). Changes are listed in the [changelog](CHANGELOG.md).

Weather data by [Open-Meteo](https://open-meteo.com/). Licensed under [GPLv3](LICENSE).
