# Changelog

All notable changes to this project are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- New design: one-screen dashboard, big temperature, 24-hour chart, 7-day range bars, and a plain-English outlook.
- A prompt with city search, recent places, "did you mean" suggestions, and `/` commands.
- `amber` (now the default) and `phosphor` themes.
- The last forecast for each place opens instantly and is kept when offline.
- Search by region or country: `"Portland, Maine"`.
- `s` searches and `/` opens the command list from any view.
- Compare: `c` adds or edits cities, and `esc` returns to the comparison after opening one.
- Info view (`i`) for air quality, UV, and place details.

### Changed

- Compare is an aligned table for up to five cities (was three columns).
- A search opens the obvious match directly instead of always asking.
- Hourly starts at the current hour.
- Charts are drawn by klima itself; `textual-plotext` is no longer needed.

### Fixed

- "Now", night, and "next 24 hours" follow the city's clock instead of the computer's.
- Typing a city that starts with a shortcut key, such as "Quebec", no longer triggers it.
- A failed refresh keeps the forecast on screen.
- Changing units or theme no longer erases comments and other settings from the config file.
- Rain figures for today cover only the rest of the day, and a modest chance is no longer called dry.
- Text stays readable (WCAG AA contrast) in every bundled theme.
- Control characters in place names no longer reach the terminal.
- An unknown theme name no longer crashes the app.

## [1.0.1] — 2026-05-03

### Fixed

- Textual SVG snapshot test for the location screen now uses fixed history data and clears `NO_COLOR` during the test so CI and local runs match the committed snapshot.

## [1.0.0] — 2026-05-03

First stable release: full TUI feature set, packaging metadata, contributor docs, and security policy.

### Added

- Help overlay (`?`), refresh (`r`), units toggle (`u`), theme cycle (`t`), hourly modal (`h`).
- Location disambiguation when geocoding returns multiple matches.
- Recent locations cache under `~/.config/klima/history.json`.
- Optional `~/.config/klima/config.toml` for theme, units, refresh interval, and default compare locations.
- Auto-refresh on a configurable interval.
- Air quality + UV summary panel (Open-Meteo Air Quality API, current values).
- Multi-city compare for two or three CLI locations.
- Wind direction arrows, sunrise/sunset line, precipitation probability on 7-day cells.
- Correct N/S/E/W coordinate labels.
- Horizontal overflow and tightened min-widths for smaller terminals.
- Public package metadata (PyPI-oriented classifiers, project URLs), semantic versioning from `klima.__version__`, and contributor documentation (`CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SECURITY.md`).

### Removed

- Unused `DailyForecast` widget module.

### Changed

- CLI switched to `argparse` (`--version`, `--theme`, `--units`, `--refresh-minutes`, `--config`, `--debug`).
- Summary row (`ItemGrid`): more horizontal space for current weather and the AQI/UV column than for the location panel (`grid-columns: auto 2fr 1fr`); all three summary cells use `heavy` borders (current weather border color still follows the condition code).
- AQI/UV strip shows **current** readings from the air-quality endpoint only (daily forecast UV max is not mixed in).
- Location panel lists each geocode field on its own labeled line (name, country, region, timezone, coordinates, elevation, population).

[Unreleased]: https://github.com/csm903/klima/compare/v1.0.1...HEAD
[1.0.1]: https://github.com/csm903/klima/compare/v1.0.0...v1.0.1
[1.0.0]: https://github.com/csm903/klima/releases/tag/v1.0.0
