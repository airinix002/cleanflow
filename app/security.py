from collections import OrderedDict
from math import ceil
from time import monotonic


class RateLimiter:
    """Fixed windows scoped by peer IP and endpoint for the single web worker."""

    def __init__(self):
        self.windows: OrderedDict[tuple[str, str], tuple[float, int]] = OrderedDict()

    def retry_after(self, key: tuple[str, str], limit: int) -> int:
        now = monotonic()
        while self.windows and next(iter(self.windows.values()))[0] <= now:
            self.windows.popitem(last=False)
        if key not in self.windows and len(self.windows) >= 10_000:
            return ceil(next(iter(self.windows.values()))[0] - now)
        ends, count = self.windows.get(key, (now + 60, 0))
        if count >= limit:
            return ceil(ends - now)
        self.windows[key] = (ends, count + 1)
        return 0


def security_headers(https: bool) -> dict[str, str]:
    headers = {
        "Content-Security-Policy": (
            "default-src 'self'; script-src 'self'; connect-src 'self'; "
            "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
            "font-src 'self' https://fonts.gstatic.com; img-src 'self' data:; "
            "object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
        ),
        "Referrer-Policy": "no-referrer",
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    }
    if https:
        headers["Strict-Transport-Security"] = "max-age=31536000"
    return headers
