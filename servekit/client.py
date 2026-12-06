"""A tiny streaming client for llama-server's /completion endpoint, stdlib only (asyncio sockets).

Why not `requests` or `httpx`? Two reasons: the lab installs nothing, and the load generator must keep
dozens of requests in flight from one process without threads. One coroutine per request is enough.

What one call measures (all times are seconds on the client clock, perf_counter):
  ttft   = first streamed token  - request sent        (queue + prefill, what the user waits for)
  itl    = gaps between later streamed tokens          (decode rhythm)
  e2e    = last byte             - request sent
and it keeps llama-server's own `timings` block (prompt_n, cache_n, prompt_ms ...), which says how many
prompt tokens were really computed and how many came from the cache.
"""
from __future__ import annotations

import asyncio
import json
import time
from dataclasses import dataclass, field
from urllib.parse import urlparse


@dataclass
class Result:
    ok: bool = False
    error: str = ""
    sent: float = 0.0          # perf_counter when the request left
    ttft: float | None = None  # seconds
    e2e: float | None = None
    itl: list[float] = field(default_factory=list)
    n_out: int = 0
    text: str = ""
    timings: dict = field(default_factory=dict)
    tokens_cached: int | None = None

    def row(self) -> dict:
        t = self.timings
        return {
            "ok": self.ok, "error": self.error, "ttft_s": self.ttft, "e2e_s": self.e2e, "n_out": self.n_out,
            "itl_mean_s": (sum(self.itl) / len(self.itl)) if self.itl else None,
            "prompt_n": t.get("prompt_n"), "cache_n": t.get("cache_n"), "prompt_ms": t.get("prompt_ms"),
            "predicted_per_second": t.get("predicted_per_second"),
        }


async def _read_body_chunks(reader: asyncio.StreamReader, chunked: bool):
    """Yield raw body bytes, decoding HTTP/1.1 chunked transfer encoding when needed."""
    if not chunked:
        while True:
            b = await reader.read(65536)
            if not b:
                return
            yield b
    while True:
        size_line = await reader.readline()
        if not size_line:
            return
        size = int(size_line.split(b";")[0].strip() or b"0", 16)
        if size == 0:
            await reader.readline()
            return
        data = await reader.readexactly(size)
        await reader.readexactly(2)  # CRLF after each chunk
        yield data


async def complete(url: str, payload: dict, timeout: float = 300.0) -> Result:
    """POST payload to {url}/completion with stream=true and time every streamed event."""
    u = urlparse(url)
    host, port = u.hostname or "127.0.0.1", u.port or 80
    body = json.dumps({**payload, "stream": True}).encode()
    req = (
        f"POST /completion HTTP/1.1\r\nHost: {host}:{port}\r\nContent-Type: application/json\r\n"
        f"Accept: text/event-stream\r\nContent-Length: {len(body)}\r\nConnection: close\r\n\r\n"
    ).encode() + body
    r = Result()
    try:
        async with asyncio.timeout(timeout):
            reader, writer = await asyncio.open_connection(host, port)
            r.sent = time.perf_counter()
            writer.write(req)
            await writer.drain()
            status = await reader.readline()
            code = int(status.split()[1]) if len(status.split()) > 1 else 0
            headers = {}
            while True:
                line = await reader.readline()
                if line in (b"\r\n", b"\n", b""):
                    break
                k, _, v = line.decode("latin-1").partition(":")
                headers[k.strip().lower()] = v.strip()
            chunked = "chunked" in headers.get("transfer-encoding", "").lower()
            buf, last = b"", None
            async for data in _read_body_chunks(reader, chunked):
                buf += data
                while b"\n\n" in buf:
                    event, buf = buf.split(b"\n\n", 1)
                    for line in event.splitlines():
                        if not line.startswith(b"data:"):
                            continue
                        now = time.perf_counter()
                        msg = json.loads(line[5:].strip())
                        if msg.get("content"):
                            if r.ttft is None:
                                r.ttft = now - r.sent
                            elif last is not None:
                                r.itl.append(now - last)
                            last = now
                            r.n_out += max(1, len(msg.get("tokens") or [None]))
                            r.text += msg["content"]
                        if msg.get("stop"):
                            r.timings = msg.get("timings") or {}
                            r.tokens_cached = msg.get("tokens_cached")
                        if "error" in msg:
                            r.error = str(msg["error"])
            r.e2e = time.perf_counter() - r.sent
            writer.close()
            if code != 200 and not r.error:
                r.error = f"HTTP {code}: {buf[:200].decode('utf-8', 'replace')}"
            r.ok = code == 200 and not r.error and r.ttft is not None
            if code == 200 and r.ttft is None and not r.error:
                r.error = "no token streamed (n_predict too small or empty output?)"
    except TimeoutError:
        r.error = f"timeout after {timeout:.0f}s"
    except (OSError, asyncio.IncompleteReadError, ValueError) as e:
        r.error = f"{type(e).__name__}: {e}"
    return r


def complete_sync(url: str, payload: dict, timeout: float = 300.0) -> Result:
    return asyncio.run(complete(url, payload, timeout))
