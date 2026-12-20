import textwrap

import pytest

from wrapper.config import ConfigError, load_config
from wrapper.fetcher import _browser_kwargs


def _load(tmp_path, fetcher, options):
    body = (
        "name: t\n"
        "url: https://example.com\n"
        f"fetcher: {fetcher}\n"
        "fetcher_options:\n"
        + textwrap.indent(options, "  ")
        + "items:\n"
        "  container: article\n"
        "  fields:\n"
        "    title: {selector: h2}\n"
    )
    path = tmp_path / "c.yaml"
    path.write_text(body)
    return load_config(path)


STEALTH_OPTS = """\
solve_cloudflare: true
block_webrtc: true
hide_canvas: true
locale: pt-PT
timezone_id: Europe/Lisbon
proxy: http://u:p@proxy:8000
"""


def test_stealth_options_reach_fetcher(tmp_path):
    cfg = _load(tmp_path, "stealth", STEALTH_OPTS)
    kwargs = _browser_kwargs(cfg.fetcher_options, cfg.request_options, stealth=True)
    assert kwargs["solve_cloudflare"] is True
    assert kwargs["block_webrtc"] is True
    assert kwargs["hide_canvas"] is True
    assert kwargs["locale"] == "pt-PT"
    assert kwargs["timezone_id"] == "Europe/Lisbon"
    assert kwargs["proxy"] == "http://u:p@proxy:8000"


def test_locale_and_timezone_for_dynamic(tmp_path):
    cfg = _load(tmp_path, "dynamic", "locale: pt-PT\ntimezone_id: Europe/Lisbon\n")
    kwargs = _browser_kwargs(cfg.fetcher_options, cfg.request_options, stealth=False)
    assert kwargs == {"locale": "pt-PT", "timezone_id": "Europe/Lisbon"}


def test_defaults_add_nothing(tmp_path):
    cfg = _load(tmp_path, "stealth", "network_idle: true\n")
    kwargs = _browser_kwargs(cfg.fetcher_options, cfg.request_options, stealth=True)
    assert kwargs == {"network_idle": True}


@pytest.mark.parametrize("fetcher", ["http", "dynamic"])
def test_stealth_only_options_rejected_for_other_fetchers(tmp_path, fetcher):
    with pytest.raises(ConfigError, match="requires 'fetcher: stealth'"):
        _load(tmp_path, fetcher, "solve_cloudflare: true\n")


@pytest.mark.parametrize("options", ["solve_cloudflare: yes please\n", "locale: ''\n", "locale: 5\n"])
def test_invalid_values(tmp_path, options):
    with pytest.raises(ConfigError):
        _load(tmp_path, "stealth", options)
