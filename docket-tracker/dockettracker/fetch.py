"""Polite HTTP access for a government site polled on a schedule.

Two rules that are not optional:

- ``robots.txt`` is read before the first request to a host and obeyed. If it
  cannot be read, the fetcher refuses rather than assuming permission.
- Requests to one host are spaced at least ``min_interval`` seconds apart.

The clock and the transport are injectable so both rules are tested without a
network.
"""

from __future__ import annotations

import time
import urllib.error
import urllib.request
import urllib.robotparser
from typing import Callable
from urllib.parse import urlsplit


class FetchRefused(RuntimeError):
    """robots.txt disallows the URL, or could not be read."""


class SourceUnavailable(RuntimeError):
    """The site could not be reached."""


def _default_get(url: str, user_agent: str, timeout: float = 30) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": user_agent})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read().decode("utf-8", errors="replace")
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise SourceUnavailable(f"{url}: {exc}") from exc


class PoliteFetcher:
    def __init__(self, user_agent: str, min_interval: float = 10.0,
                 get: Callable[[str, str], str] | None = None,
                 clock: Callable[[], float] = time.monotonic,
                 sleep: Callable[[float], None] = time.sleep):
        self.user_agent = user_agent
        self.min_interval = min_interval
        self._get = get or _default_get
        self._clock = clock
        self._sleep = sleep
        self._robots: dict[str, urllib.robotparser.RobotFileParser] = {}
        self._last: dict[str, float] = {}

    def _wait(self, host: str) -> None:
        last = self._last.get(host)
        if last is not None:
            gap = self._clock() - last
            if gap < self.min_interval:
                self._sleep(self.min_interval - gap)
        self._last[host] = self._clock()

    def _robots_for(self, scheme: str, host: str) -> urllib.robotparser.RobotFileParser:
        if host not in self._robots:
            self._wait(host)
            try:
                body = self._get(f"{scheme}://{host}/robots.txt", self.user_agent)
            except SourceUnavailable as exc:
                raise FetchRefused(f"robots.txt for {host} unreadable; not fetching") from exc
            rp = urllib.robotparser.RobotFileParser()
            rp.parse(body.splitlines())
            self._robots[host] = rp
        return self._robots[host]

    def get(self, url: str) -> str:
        parts = urlsplit(url)
        rp = self._robots_for(parts.scheme, parts.netloc)
        if not rp.can_fetch(self.user_agent, url):
            raise FetchRefused(f"robots.txt disallows {url}")
        delay = rp.crawl_delay(self.user_agent)
        if delay and delay > self.min_interval:
            self.min_interval = float(delay)
        self._wait(parts.netloc)
        return self._get(url, self.user_agent)
