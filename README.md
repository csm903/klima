<p align="center">
  <img src="https://github.com/user-attachments/assets/d5c865be-0ef6-4411-a9f5-eb9a1bd5ee14" alt="A cloud with sun peeking behind" width="320">
</p>

<h1 align="center">klima</h1>

<p align="center">
  <a href="https://github.com/YOUR_GITHUB_USER/klima/actions/workflows/ci.yml"><img src="https://github.com/YOUR_GITHUB_USER/klima/actions/workflows/ci.yml/badge.svg" alt="CI status"></a>
  <img src="https://img.shields.io/badge/python-3.12%2B-blue?style=flat-square" alt="Python 3.12+">
  <a href="https://github.com/YOUR_GITHUB_USER/klima/releases/tag/v1.0.0"><img src="https://img.shields.io/badge/version-1.0.0-informational?style=flat-square" alt="Version 1.0.0"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-GPLv3-blue?style=flat-square" alt="GNU GPLv3"></a>
</p>

<p align="center">
  <strong>Terminal weather at a glance</strong> — minimal TUI built with Python and Textual.
</p>
<p align="center">
  <a href="#demo">Demo</a> •
  <a href="#features">Features</a> •
  <a href="#quick-start">Quick start</a> •
  <a href="#project-structure">Structure</a> •
  <a href="#contributing">Contributing</a> •
  <a href="#releases--versioning">Releases</a>
</p>

---

## Demo

![The klima dashboard: current weather, a 24-hour chart, and a 7-day forecast](docs/dashboard.png)

| Start screen | Compare |
|---|---|
| ![Start screen with recent places](docs/home.png) | ![Three cities compared](docs/compare.png) |

These use sample data. To record a GIF of the real thing, run `vhs docs/demo.tape` with [VHS](https://github.com/charmbracelet/vhs) installed.

**klima** runs entirely in the terminal and gets its data from **[Open-Meteo](https://open-meteo.com/)**, with no signup or API key.

## Features

- **Everything on one screen.** Current weather, the next 24 hours, and the week fit a standard 80×24 terminal. Larger terminals get a bigger chart, and narrow ones a stacked layout.
- **Plain English.** "Rain easing by 18:00" sits under the temperature.
- **A prompt.** Type a city, or `/` for commands. Recent places are one keypress away.
- **Compare** up to five cities in aligned rows on a shared scale.
- **Works offline.** The last forecast opens instantly and is clearly marked when it could not be updated.
- **Themes.** `amber` by default, `phosphor` for green-screen nostalgia, plus Nord, Gruvbox and others.

## Quick start

**Prerequisites:** Python 3.12+, **[uv](https://docs.astral.sh/uv/)** (recommended) or pip.

```bash
git clone https://github.com/YOUR_GITHUB_USER/klima.git && cd klima
uv sync --all-groups
```

Then:

```bash
uv run klima                               # start at the prompt
uv run klima Berlin                        # open a city
uv run klima "Portland, Maine"             # narrow by region or country
uv run klima Paris "New York" Tokyo        # compare up to five
uv run klima --theme phosphor --units imperial
uv run klima --debug                       # log to ~/.cache/klima/klima.log
```

When one match is far bigger than the rest, klima opens it directly (Berlin is the one in Germany). Otherwise it asks.

### Keys

| Key | Command | |
|---|---|---|
| `/` | | open the prompt |
| `h` | `/hourly` | next 48 hours |
| `c` | `/compare paris, tokyo` | compare cities |
| `i` | `/info` | air quality, UV, place details |
| `u` | `/units` | °C or °F |
| `t` | `/theme name` | next theme, or pick one |
| `r` | `/refresh` | fetch the latest forecast |
| `?` | `/help` | all keys and commands |
| `esc` | | go back |
| `q` | `/quit` | quit (`ctrl+c` works everywhere) |

After you publish or fork, replace `YOUR_GITHUB_USER` in this README, in [`pyproject.toml`](pyproject.toml) (`[project.urls]`), and in [`CHANGELOG.md`](CHANGELOG.md) link footers so badges and links resolve.

## Example config (`~/.config/klima/config.toml`)

```toml
theme = "amber"
units = "metric"
refresh_minutes = 30

# Opened when you launch with no arguments:
locations = ["Berlin", "London"]
```

Changing units or theme in the app updates only that line, so your comments stay.

## Tech stack

- **Python 3.12+** — typed where practical (`py.typed` shipped).
- **[Textual](https://textual.textualize.io/)** — layout, input, timers, themes.
- **[tomlkit](https://github.com/python-poetry/tomlkit)** — edits the config file without losing comments.
- **requests** — HTTP on background threads.
- **Open-Meteo** — weather, geocoding, CAMS-style air-quality endpoint.

## Engineering notes

Useful context if you are reviewing this repo or comparing it to other CLI projects:

- **CI** (GitHub Actions): Ruff format + lint, Mypy, pytest, and a release wheel build on Python 3.12 and 3.13 ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)).
- **Tests**: unit tests, end-to-end tests against a fake weather source, and SVG snapshots of every screen. CI requires 90% coverage.
- **Packaging**: [Hatchling](https://hatch.pypa.io/) + **uv**; version is the `__version__` string in [`src/klima/__init__.py`](src/klima/__init__.py) (single source for `klima --version` and the built wheel).
- **No API keys** for the default weather path (public Open-Meteo endpoints over HTTPS).

## Project structure

```
src/klima/
├── main.py           # command line
├── app.py            # which view is showing; what keys and the prompt do
├── api.py            # Open-Meteo client
├── models.py         # typed places and forecasts, city-local time
├── storage.py        # recent places, last known forecasts
├── config.py         # config.toml
├── commands.py       # the one table behind keys, / commands, and help
├── outlook.py        # "rain easing by 18:00"
├── draw.py           # big digits, braille lines, bars, weather art
├── palette.py        # themes and colour meanings
├── views/            # pure functions: data in, styled text out
└── widgets/          # the prompt and its menu
tests/                # unit, end-to-end, and screenshot tests
```

## Contributing

See **[CONTRIBUTING.md](CONTRIBUTING.md)** for setup, the same commands CI runs, and how to update snapshots. The **[Code of Conduct](CODE_OF_CONDUCT.md)** applies to issues and pull requests. Security disclosures: **[SECURITY.md](SECURITY.md)**.

Quick local check:

```bash
uv sync --all-groups
uv run ruff format --check . && uv run ruff check . && uv run mypy src/klima && uv run pytest tests/
```

Issue templates: [bug report](.github/ISSUE_TEMPLATE/bug_report.yml), [feature request](.github/ISSUE_TEMPLATE/feature_request.yml). Pull requests use [`.github/pull_request_template.md`](.github/pull_request_template.md).

## Releases & versioning

**Current release: [1.0.0](https://github.com/YOUR_GITHUB_USER/klima/releases/tag/v1.0.0)** — first stable line under [Semantic Versioning](https://semver.org/). Summary of changes: **[CHANGELOG.md](CHANGELOG.md)**. Installable version string: `klima --version` (from `klima.__version__`).

## License

GNU GPLv3 — see [LICENSE](LICENSE).
