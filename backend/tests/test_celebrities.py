#!/usr/bin/env python3
"""
Unit tests for OSINT connectors (SocialProfiler, UsernameEnum, BreachLookup)
with mocked HTTP responses so they run deterministically offline.
"""

import asyncio
import os
import sys
from unittest.mock import AsyncMock, MagicMock, patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.connectors.breach_lookup import BreachLookupConnector
from app.connectors.social_profiler import SocialProfilerConnector
from app.connectors.username_enum import UsernameEnumConnector


def _make_response(status_code: int, text: str = "", json_data=None, url: str = "https://example.com"):
    resp = MagicMock()
    resp.status_code = status_code
    resp.text = text
    resp.url = url
    if json_data is not None:
        resp.json.return_value = json_data
    return resp


async def test_social_profiler():
    """Test social profiler connector with mocked Instagram/LinkedIn HTML responses."""
    connector = SocialProfilerConnector()

    async def fake_get(url, **kwargs):
        if "instagram.com" in url:
            return _make_response(
                200,
                text='<html><meta property="og:title" content="Virat Kohli (@virat.kohli) • Instagram photos and videos" /></html>',
                url=url,
            )
        return _make_response(404, text="Not Found", url=url)

    mock_client = MagicMock()
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)
    mock_client.get = AsyncMock(side_effect=fake_get)

    with patch("app.connectors.social_profiler.httpx.AsyncClient", return_value=mock_client):
        findings = await connector.run("virat.kohli")

    assert len(findings) >= 1
    assert any(f.result_type == "instagram_profile" for f in findings)


async def test_username_enum():
    """Test username enumeration connector with mocked GitHub and Reddit responses."""
    connector = UsernameEnumConnector()

    async def fake_get(url, **kwargs):
        if "github.com/defunkt" in url:
            return _make_response(200, text="<html>defunkt avatar</html>", url=url)
        return _make_response(404, text="Not Found", url=url)

    mock_client = MagicMock()
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)
    mock_client.get = AsyncMock(side_effect=fake_get)

    with patch("app.connectors.username_enum.httpx.AsyncClient", return_value=mock_client):
        findings = await connector.run("defunkt")

    assert len(findings) == 1
    assert "github.com/defunkt" in findings[0].result_value


async def test_breach_lookup():
    """Test breach lookup connector with mocked XposedOrNot response."""
    connector = BreachLookupConnector()

    async def fake_get(url, **kwargs):
        return _make_response(
            200,
            json_data={
                "ExposedBreaches": {
                    "breaches_details": [
                        {"breach": "Adobe", "xposed_data": "Email;Password", "xposed_date": "2013"},
                        {"breach": "LinkedIn", "xposed_data": "Email;Password", "xposed_date": "2012"},
                    ]
                }
            },
            url=url,
        )

    mock_client = MagicMock()
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)
    mock_client.get = AsyncMock(side_effect=fake_get)

    with patch("app.connectors.breach_lookup.httpx.AsyncClient", return_value=mock_client):
        findings = await connector.run("user@gmail.com")

    assert len(findings) == 2
    assert any("Adobe" in f.result_value for f in findings)
    assert any("LinkedIn" in f.result_value for f in findings)


async def main():
    await test_social_profiler()
    await test_username_enum()
    await test_breach_lookup()


if __name__ == "__main__":
    asyncio.run(main())
