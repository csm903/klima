"""Settings, history, the forecast cache, and the command line."""

from __future__ import annotations

import logging
import tomllib
from datetime import timedelta
from pathlib import Path

import pytest
from support import BERLIN, NOW, PARIS, payload

from klima import __version__, paths
from klima.config import load_settings, save_setting
from klima.main import build_parser, main, resolve
from klima.models import Place
from klima.storage import History, ReportCache


def test_defaults_without_a_file() -> None:
    settings = load_settings()
    assert (settings.theme, settings.units, settings.refresh_minutes) == ("amber", "metric", 30)


def test_settings_are_read_and_checked(tmp_path: Path) -> None:
    path = tmp_path / "c.toml"
    path.write_text('theme="nord"\nunits="kelvin"\nrefresh_minutes=0\nlocations=["Rome", 3, " "]')
    settings = load_settings(path)
    assert settings.theme == "nord"
    assert settings.units == "metric"
    assert settings.refresh_minutes == 1
    assert settings.locations == ["Rome"]


def test_broken_settings_are_ignored_and_never_overwritten(tmp_path: Path) -> None:
    path = tmp_path / "c.toml"
    path.write_text("theme = ")
    assert load_settings(path).theme == "amber"
    assert not save_setting(path, "theme", "nord")
    assert path.read_text() == "theme = "


def test_saving_keeps_comments_and_unknown_keys(tmp_path: Path) -> None:
    path = tmp_path / "c.toml"
    path.write_text('# mine\ntheme = "nord"\nfavourite = "x"  # keep\n')
    assert save_setting(path, "units", "imperial")
    text = path.read_text()
    assert "# mine" in text and "# keep" in text
    assert tomllib.loads(text) == {"theme": "nord", "favourite": "x", "units": "imperial"}


def test_saving_creates_the_folder(tmp_path: Path) -> None:
    path = tmp_path / "new" / "c.toml"
    assert save_setting(path, "theme", "nord")
    assert load_settings(path).theme == "nord"


def test_history_is_newest_first_without_repeats(tmp_path: Path) -> None:
    path = tmp_path / "h.json"
    history = History(path)
    for place in (BERLIN, PARIS, BERLIN):
        history.add(place)
    assert History(path).places == [BERLIN, PARIS]


def test_history_is_bounded(tmp_path: Path) -> None:
    history = History(tmp_path / "h.json")
    for i in range(30):
        history.add(Place(f"P{i}", float(i), 0.0))
    assert len(history.places) == 20
    assert history.places[0].name == "P29"


@pytest.mark.parametrize("text", ["{", '{"a": 1}', '[1, {"name": "x"}]'])
def test_damaged_history_counts_as_empty(tmp_path: Path, text: str) -> None:
    path = tmp_path / "h.json"
    path.write_text(text)
    assert History(path).places == []


def test_unwritable_storage_is_not_fatal(tmp_path: Path) -> None:
    blocker = tmp_path / "file"
    blocker.write_text("")
    history = History(blocker / "h.json")
    history.add(BERLIN)
    assert history.places == [BERLIN]
    assert not save_setting(blocker / "c.toml", "theme", "nord")


def test_cache_returns_recent_reports_only(tmp_path: Path) -> None:
    path = tmp_path / "r.json"
    ReportCache(path).put(BERLIN, payload(), NOW)
    cache = ReportCache(path)
    found = cache.get(BERLIN, NOW + timedelta(hours=3))
    assert found is not None and found.fetched_at == NOW
    assert found.air.us_aqi == 42
    assert cache.get(BERLIN, NOW + timedelta(hours=25)) is None
    assert cache.get(PARIS, NOW) is None


def test_cache_is_bounded_and_tolerates_damage(tmp_path: Path) -> None:
    path = tmp_path / "r.json"
    cache = ReportCache(path)
    for i in range(25):
        cache.put(Place(f"P{i}", float(i), 0.0), {"forecast": {}, "air": None}, NOW)
    assert cache.get(Place("P0", 0.0, 0.0), NOW) is None
    assert cache.get(Place("P24", 24.0, 0.0), NOW) is not None
    path.write_text(f'{{"{BERLIN.key}": {{"fetched_at": "never"}}}}')
    assert ReportCache(path).get(BERLIN, NOW) is None


def test_command_line_wins_over_the_file() -> None:
    save_setting(paths.config_file(), "theme", "nord")
    save_setting(paths.config_file(), "locations", ["Rome"])
    settings, locations = resolve(build_parser().parse_args([]))
    assert (settings.theme, locations) == ("nord", ["Rome"])
    arguments = ["--theme", "phosphor", "--units", "imperial", "--refresh-minutes", "9999", "Oslo"]
    settings, locations = resolve(build_parser().parse_args(arguments))
    assert (settings.theme, settings.units, locations) == ("phosphor", "imperial", ["Oslo"])
    assert settings.refresh_minutes == 720


def test_main_starts_the_app(monkeypatch: pytest.MonkeyPatch) -> None:
    started: list[object] = []
    monkeypatch.setattr("klima.main.KlimaApp.run", lambda app: started.append(app))
    root = logging.getLogger()
    level, handlers = root.level, root.handlers[:]
    try:
        main(["--debug", "Berlin"])
        assert paths.log_file().exists()
    finally:
        for handler in set(root.handlers) - set(handlers):
            handler.close()
        root.handlers[:] = handlers
        root.setLevel(level)
    assert len(started) == 1


def test_version(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit):
        main(["--version"])
    assert capsys.readouterr().out.strip() == f"klima {__version__}"
