<h1 align="center">klima</h1>

<p align="center">
  A terminal weather app without the bloat of modern web apps.<br>
  It uses Open-Meteo, so you don't need an account or an API key.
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

## Features

- Shows current weather, the next 24 hours and the week on one 80×24 screen
- Sums up what's coming in a sentence, like "rain likely from 13:00"
- Compares up to five cities side by side
- Keeps the last forecast, so it still opens when you're offline
- Works entirely from the keyboard: `s` to search, `/` for commands

<table>
  <tr>
    <td width="50%"><img src="docs/compare.png" alt="Reykjavik, New York, Tokyo and Sydney compared in aligned rows"></td>
    <td width="50%"><img src="docs/commands.png" alt="The command menu open above the prompt"></td>
  </tr>
  <tr>
    <td align="center">Comparing four cities</td>
    <td align="center">The command menu (<code>/</code>)</td>
  </tr>
</table>

## Usage

```bash
klima                               # search, or pick a recent city
klima "Portland, Maine"             # narrow by region or country
klima Reykjavik "New York" Tokyo    # compare
klima Lisbon --theme phosphor       # green theme, shown below
```

Press `?` in the app to see all the keys.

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
<summary><strong>How it's built</strong></summary>

klima is written in Python with [Textual](https://textual.textualize.io/). Each screen is a function that takes weather data and returns styled text, which keeps them easy to test. The keys, `/` commands and help screen all come from one table in `commands.py`. The tests include screenshots of the main screens, and CI requires 90% coverage.

</details>

## Contributing

Setup and checks are in [CONTRIBUTING.md](CONTRIBUTING.md). Changes are listed in the [changelog](CHANGELOG.md).

Weather data by [Open-Meteo](https://open-meteo.com/). Licensed under [GPLv3](LICENSE).
