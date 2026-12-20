#!/usr/bin/env python3
"""Stdlib-only Python 3 CDP video renderer for PKE-01 playlist episodes.

Drives headless Chromium over Chrome DevTools Protocol (CDP) via a minimal
RFC-6455 WebSocket client, pipes PNG frames into ``ffmpeg`` alongside
synthesized WAV audio tracks, and writes H.264/AAC MP4 files on CPU.
"""

import base64
import json
import os
from pathlib import Path
import re
import shutil
import socket
import struct
import subprocess
import sys
import threading
import time
from urllib.parse import urlparse
import urllib.request

WORK = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.dirname(WORK)
FPS = 30


def resolve_chrome() -> str:
    """Locate a headless Chromium executable on the host system.

    Checks ``CHROME_BIN``, standard binary names on ``PATH``, and the local
    Playwright browser cache.

    Returns:
        Absolute path to a headless Chromium binary.

    Raises:
        RuntimeError: If no supported Chromium binary is found.
    """
    env_bin = os.environ.get("CHROME_BIN", "").strip()
    if env_bin and os.path.isfile(env_bin):
        return env_bin
    candidates = (
        "chrome-headless-shell",
        "chromium",
        "chromium-browser",
        "google-chrome",
        "google-chrome-stable",
    )
    for name in candidates:
        found = shutil.which(name)
        if found:
            return found
    pw_cache = Path.home() / ".cache" / "ms-playwright"
    if pw_cache.is_dir():
        for entry in sorted(pw_cache.iterdir(), reverse=True):
            if not entry.name.startswith("chromium_headless_shell-"):
                continue
            subpaths = (
                "chrome-headless-shell-linux64/chrome-headless-shell",
                "chrome-linux/headless_shell",
            )
            for sub in subpaths:
                cand = entry / sub
                if cand.is_file():
                    return str(cand)
    raise RuntimeError(
        "Headless Chromium not found; set CHROME_BIN or install chromium / "
        "playwright chromium_headless_shell."
    )


def resolve_ffmpeg() -> str:
    """Locate an ``ffmpeg`` binary via ``FFMPEG_BIN`` or ``PATH``.

    Returns:
        Absolute path to the ``ffmpeg`` executable.

    Raises:
        RuntimeError: If ``ffmpeg`` cannot be located.
    """
    env_bin = os.environ.get("FFMPEG_BIN", "").strip()
    if env_bin and os.path.isfile(env_bin):
        return env_bin
    found = shutil.which("ffmpeg")
    if found:
        return found
    raise RuntimeError(
        "ffmpeg not found in PATH; set FFMPEG_BIN or install ffmpeg."
    )


class SimpleWS:
    """Minimal RFC-6455 client WebSocket over a stdlib TCP socket.

    Handles large fragmented or unfragmented CDP JSON frames without
    third-party WebSocket dependencies.

    Attributes:
        sock: Connected TCP socket to the DevTools WebSocket endpoint.
        extra: Buffered bytes received immediately after the HTTP handshake.
    """

    def __init__(self, ws_url: str) -> None:
        """Open a TCP connection and complete the RFC-6455 handshake.

        Args:
            ws_url: ``ws://`` URL of the target DevTools page endpoint.

        Raises:
            RuntimeError: If the peer closes early or rejects the upgrade.
        """
        parsed = urlparse(ws_url)
        host = parsed.hostname or "127.0.0.1"
        port = parsed.port or 80
        path = parsed.path + (f"?{parsed.query}" if parsed.query else "")
        self.sock = socket.create_connection((host, port), timeout=30.0)
        key = base64.b64encode(os.urandom(16)).decode("ascii")
        req = (
            f"GET {path} HTTP/1.1\r\n"
            f"Host: {host}:{port}\r\n"
            "Upgrade: websocket\r\n"
            "Connection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\n"
            "Sec-WebSocket-Version: 13\r\n\r\n"
        )
        self.sock.sendall(req.encode("ascii"))
        buf = b""
        while b"\r\n\r\n" not in buf:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise RuntimeError("WS handshake closed")
            buf += chunk
        head, self.extra = buf.split(b"\r\n\r\n", 1)
        if b"101" not in head.splitlines()[0]:
            raise RuntimeError(f"WS handshake failed: {head!r}")

    def _recv_exact(self, n: int) -> bytes:
        """Read exactly ``n`` bytes from the buffered socket stream.

        Args:
            n: Exact byte count to read.

        Returns:
            Byte string of length ``n``.

        Raises:
            RuntimeError: If the socket reaches EOF before ``n`` bytes arrive.
        """
        out = bytearray()
        if self.extra:
            take = min(n, len(self.extra))
            out.extend(self.extra[:take])
            self.extra = self.extra[take:]
        while len(out) < n:
            chunk = self.sock.recv(min(65536, n - len(out)))
            if not chunk:
                raise RuntimeError("WS EOF")
            out.extend(chunk)
        return bytes(out)

    def send_text(self, text: str) -> None:
        """Encode and transmit a masked UTF-8 WebSocket text frame.

        Args:
            text: UTF-8 string payload to transmit.
        """
        data = text.encode("utf-8")
        mask = os.urandom(4)
        n = len(data)
        header = bytearray([0x81])
        if n < 126:
            header.append(0x80 | n)
        elif n < 65536:
            header.append(0x80 | 126)
            header.extend(struct.pack("!H", n))
        else:
            header.append(0x80 | 127)
            header.extend(struct.pack("!Q", n))
        header.extend(mask)
        masked = bytes(b ^ mask[i & 3] for i, b in enumerate(data))
        self.sock.sendall(bytes(header) + masked)

    def recv_text(self) -> str:
        """Receive and decode the next complete WebSocket text message.

        Returns:
            Decoded UTF-8 text payload.

        Raises:
            RuntimeError: If the peer sends a close frame or disconnects.
        """
        chunks = []
        while True:
            b1, b2 = self._recv_exact(2)
            fin = (b1 >> 7) & 1
            opcode = b1 & 0x0F
            masked = (b2 >> 7) & 1
            length = b2 & 0x7F
            if length == 126:
                length = struct.unpack("!H", self._recv_exact(2))[0]
            elif length == 127:
                length = struct.unpack("!Q", self._recv_exact(8))[0]
            mask = self._recv_exact(4) if masked else None
            payload = self._recv_exact(length)
            if mask:
                payload = bytes(
                    b ^ mask[i & 3] for i, b in enumerate(payload)
                )
            if opcode == 8:
                raise RuntimeError("WS closed by peer")
            if opcode == 9:
                continue
            chunks.append(payload)
            if fin:
                return b"".join(chunks).decode("utf-8")

    def close(self) -> None:
        """Close the underlying TCP socket, suppressing teardown errors."""
        try:
            self.sock.close()
        except Exception:
            pass


def render_episode(ep_id: str, spec: dict) -> None:
    """Render a single episode from ``timeline_spec.json`` into an MP4 file.

    Args:
        ep_id: Episode key within ``spec["episodes"]`` (e.g., ``"ep01"``).
        spec: Parsed contents of ``timeline_spec.json``.

    Raises:
        RuntimeError: If Chromium startup, CDP calls, or ``ffmpeg`` fails.
    """
    chrome_bin = resolve_chrome()
    ffmpeg_bin = resolve_ffmpeg()
    ep = spec["episodes"][ep_id]
    total_frames = int(round(ep["duration"] * FPS))
    scene_url = "file://" + os.path.join(WORK, "scene_player.html")
    wav_path = os.path.join(WORK, f"{ep_id}_audio.wav")
    out_mp4 = os.path.join(OUT_DIR, ep["filename"])
    tmp_mp4 = os.path.join(OUT_DIR, f".{ep['filename']}.tmp.mp4")

    proc = subprocess.Popen(
        [
            chrome_bin,
            "--no-sandbox",
            "--disable-gpu",
            "--disable-dev-shm-usage",
            "--disable-extensions",
            "--disable-background-networking",
            "--mute-audio",
            "--remote-debugging-port=0",
            "--window-size=1280,720",
            scene_url,
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )

    ws_url = None
    t_dead = time.time() + 20.0
    while time.time() < t_dead:
        line = proc.stderr.readline().decode("utf-8", errors="ignore")
        if not line:
            break
        match = re.search(r"DevTools listening on (ws://\S+)", line)
        if match:
            ws_url = match.group(1)
            break
    if not ws_url:
        proc.kill()
        raise RuntimeError(f"[{ep_id}] Chrome DevTools startup timeout")

    port = urlparse(ws_url).port
    targets_url = f"http://127.0.0.1:{port}/json"
    with urllib.request.urlopen(targets_url, timeout=10) as resp:
        targets = json.loads(resp.read().decode("utf-8"))
    page_ws = next(
        t["webSocketDebuggerUrl"]
        for t in targets
        if t.get("type") == "page"
    )

    ws = SimpleWS(page_ws)
    msg_id = 0

    def cdp(method: str, params=None) -> dict:
        """Send a CDP command and wait for its matching response payload.

        Args:
            method: Chrome DevTools Protocol method name.
            params: Optional dictionary of method parameters.

        Returns:
            The ``result`` dictionary returned by DevTools.

        Raises:
            RuntimeError: If DevTools returns an error payload.
        """
        nonlocal msg_id
        msg_id += 1
        cur = msg_id
        ws.send_text(
            json.dumps({"id": cur, "method": method, "params": params or {}})
        )
        while True:
            msg = json.loads(ws.recv_text())
            if msg.get("id") == cur:
                if "error" in msg:
                    raise RuntimeError(f"CDP {method} error: {msg['error']}")
                return msg.get("result", {})

    ff = None
    try:
        cdp(
            "Emulation.setDeviceMetricsOverride",
            {
                "width": 1280,
                "height": 720,
                "deviceScaleFactor": 1,
                "mobile": False,
            },
        )
        time.sleep(0.45)
        cdp(
            "Runtime.evaluate",
            {"expression": f"window.loadSpec({json.dumps(spec)});"},
        )

        ff = subprocess.Popen(
            [
                ffmpeg_bin,
                "-y",
                "-loglevel",
                "error",
                "-threads",
                "2",
                "-f",
                "image2pipe",
                "-vcodec",
                "png",
                "-framerate",
                str(FPS),
                "-i",
                "-",
                "-i",
                wav_path,
                "-c:v",
                "libx264",
                "-threads",
                "2",
                "-preset",
                "medium",
                "-crf",
                "18",
                "-pix_fmt",
                "yuv420p",
                "-r",
                str(FPS),
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                "-ar",
                "48000",
                "-movflags",
                "+faststart",
                "-shortest",
                tmp_mp4,
            ],
            stdin=subprocess.PIPE,
        )

        t0 = time.time()
        for frame_idx in range(total_frames):
            t_sec = frame_idx / float(FPS)
            expr = f'window.renderAt("{ep_id}", {t_sec:.4f});'
            cdp("Runtime.evaluate", {"expression": expr})
            res = cdp("Page.captureScreenshot", {"format": "png"})
            png_bytes = base64.b64decode(res["data"])
            ff.stdin.write(png_bytes)
            done = frame_idx + 1
            if done % 300 == 0 or done == total_frames:
                elapsed = time.time() - t0
                print(
                    f"[{ep_id}] {done}/{total_frames} frames "
                    f"({elapsed:.1f}s)",
                    flush=True,
                )

        ff.stdin.close()
        rc = ff.wait()
        if rc != 0:
            raise RuntimeError(f"[{ep_id}] ffmpeg exited {rc}")
        os.replace(tmp_mp4, out_mp4)
        size = os.path.getsize(out_mp4)
        print(f"[{ep_id}] DONE -> {out_mp4} ({size} bytes)", flush=True)
    finally:
        ws.close()
        try:
            proc.terminate()
            proc.wait(timeout=5)
        except Exception:
            proc.kill()


def main() -> None:
    """Load ``timeline_spec.json`` and render requested episodes in parallel.

    Renders all episodes by default, or only the episode IDs provided on the
    command line.

    Raises:
        SystemExit: Exits with status 1 if any episode fails to render.
    """
    spec_path = os.path.join(WORK, "timeline_spec.json")
    with open(spec_path, "r", encoding="utf-8") as handle:
        spec = json.load(handle)

    ep_ids = sys.argv[1:] if len(sys.argv) > 1 else list(
        spec["episodes"].keys()
    )
    errors = []

    def worker(eid: str) -> None:
        """Execute ``render_episode`` for one episode and capture exceptions.

        Args:
            eid: Episode identifier from ``timeline_spec.json``.
        """
        try:
            render_episode(eid, spec)
        except Exception as exc:
            errors.append((eid, exc))
            print(f"[{eid}] ERROR: {exc}", file=sys.stderr, flush=True)

    threads = [threading.Thread(target=worker, args=(eid,)) for eid in ep_ids]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    if errors:
        sys.exit(1)
    print("ALL EPISODES COMPLETE", flush=True)


if __name__ == "__main__":
    main()
