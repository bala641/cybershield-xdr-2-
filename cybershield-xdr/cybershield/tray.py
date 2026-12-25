"""System tray app for CyberShield XDR."""
from __future__ import annotations
import os
import time


class CyberShieldTray:
    """System tray app using pystray (Windows/Linux) or rumps (macOS)."""

    def __init__(self, cfg, auth_token: str):
        self.cfg = cfg
        self._token = auth_token
        self._paused = False
        self._real_actions = False

    def _api(self, method: str, path: str, json: dict | None = None):
        """Authenticated request to the engine dashboard."""
        try:
            import requests as req
            from .auth import AuthManager
            ts = str(int(time.time()))
            sig = AuthManager.sign(ts, self._token)
            headers = {"X-CyberShield-Token": sig, "X-Token-Ts": ts,
                       "X-CSRF-Token": sig}  # same sig reused as CSRF token
            url = f"http://{self.cfg.host}:{self.cfg.port}{path}"
            r = getattr(req, method)(url, headers=headers, json=json, timeout=5)
            return r.json()
        except Exception:
            return {}

    def on_open_dashboard(self):
        """Open dashboard with one-time authenticated link."""
        try:
            from .auth import AuthManager
            import webbrowser
            link = AuthManager.make_one_time_link(
                f"http://{self.cfg.host}:{self.cfg.port}", self._token)
            webbrowser.open(link)
        except Exception:
            pass

    def on_pause(self):
        """Pause the engine (events are discarded)."""
        self._api("post", "/api/engine/pause")
        self._paused = True

    def on_resume(self):
        """Resume the engine."""
        self._api("post", "/api/engine/resume")
        self._paused = False

    def on_enable_real_actions(self):
        """Admin only. Disables dry-run for the current engine session."""
        if self._is_admin():
            self._api("post", "/api/engine/real-actions")
            self._real_actions = True

    def _is_admin(self) -> bool:
        """Check if running with admin/root privileges."""
        try:
            if os.name == "nt":
                import ctypes
                return bool(ctypes.windll.shell32.IsUserAnAdmin())
            return os.geteuid() == 0
        except Exception:
            return False

    def run(self):
        """Start the platform-specific tray event loop."""
        # Try pystray first (Windows/Linux)
        try:
            self._run_pystray()
            return
        except ImportError:
            pass

        # Try rumps (macOS)
        try:
            self._run_rumps()
            return
        except ImportError:
            pass

        # Neither library available — no-op
        print("Warning: neither pystray nor rumps is installed; tray app disabled.")

    def _run_pystray(self):
        """Run tray app using pystray (Windows/Linux)."""
        import pystray
        from PIL import Image, ImageDraw

        # Create a simple icon
        def create_icon():
            img = Image.new("RGB", (64, 64), "blue")
            draw = ImageDraw.Draw(img)
            draw.rectangle([16, 16, 48, 48], fill="white")
            return img

        def on_quit(icon, item):
            icon.stop()

        icon = pystray.Icon(
            "CyberShield",
            create_icon(),
            "CyberShield XDR",
            menu=pystray.Menu(
                pystray.MenuItem("Open Dashboard", lambda: self.on_open_dashboard()),
                pystray.MenuItem("Pause", lambda: self.on_pause(),
                                 visible=lambda item: not self._paused),
                pystray.MenuItem("Resume", lambda: self.on_resume(),
                                 visible=lambda item: self._paused),
                pystray.MenuItem("Enable Real Actions", lambda: self.on_enable_real_actions(),
                                 visible=lambda item: self._is_admin() and not self._real_actions),
                pystray.MenuItem("Quit", on_quit)
            )
        )
        icon.run()

    def _run_rumps(self):
        """Run tray app using rumps (macOS)."""
        import rumps

        class CyberShieldApp(rumps.App):
            def __init__(self, tray):
                super().__init__("CyberShield XDR", "🛡")
                self.tray = tray

            @rumps.clicked("Open Dashboard")
            def open_dash(self, _):
                self.tray.on_open_dashboard()

            @rumps.clicked("Pause")
            def pause(self, _):
                self.tray.on_pause()

            @rumps.clicked("Resume")
            def resume(self, _):
                self.tray.on_resume()

            @rumps.clicked("Enable Real Actions")
            def enable_real(self, _):
                if self.tray._is_admin():
                    self.tray.on_enable_real_actions()

        app = CyberShieldApp(self)
        app.run()
