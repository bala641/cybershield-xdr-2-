#!/usr/bin/env python
"""CyberShield XDR - Single EXE Entry Point with pywebview Dashboard."""
import sys
import os
import time
import threading
import requests
from pathlib import Path

# Add current directory to path for imports
if getattr(sys, 'frozen', False):
    # Running as compiled executable
    application_path = sys._MEIPASS
else:
    # Running as script
    application_path = os.path.dirname(os.path.abspath(__file__))

sys.path.insert(0, application_path)

from config import Config
from cybershield.database import Database
from cybershield.engine import Engine
from cybershield.cve.lookup import CVEIntelligence
from cybershield.response import ResponseEngine
from cybershield.simulator import Simulator
from cybershield.paths import AppPaths
from cybershield.dashboard.app import create_app
from cybershield.auth import AuthManager


def wait_for_server_ready(port=5000, timeout=10):
    """Wait for Flask server to be ready."""
    start_time = time.time()
    while time.time() - start_time < timeout:
        try:
            response = requests.get(f"http://127.0.0.1:{port}/", timeout=1)
            if response.status_code in [200, 302, 403]:  # Any valid response
                return True
        except requests.exceptions.ConnectionError:
            time.sleep(0.1)
        except Exception:
            time.sleep(0.1)
    return False


def open_dashboard_window(port=5000):
    """Open dashboard in pywebview window with auto-login."""
    import webview
    
    # Wait for server to be ready
    if not wait_for_server_ready(port):
        print("Error: Flask server did not start in time")
        return
    
    # Generate or load master token
    token_path = AppPaths.token_path()
    if token_path.exists():
        master = AuthManager.load(token_path)
    else:
        master = AuthManager.generate_and_save(token_path)
    
    # Request one-time login code from the dashboard
    # The master token is sent via headers, never in the URL
    base_url = f"http://127.0.0.1:{port}"
    ts = str(int(time.time()))
    sig = AuthManager.sign(ts, master)
    
    try:
        response = requests.post(
            f"{base_url}/api/login-code",
            headers={
                "X-CyberShield-Token": sig,
                "X-Token-Ts": ts
            },
            timeout=5
        )
        response.raise_for_status()
        data = response.json()
        login_url = base_url + data["url"]
    except Exception as e:
        print(f"Error: Failed to get login code: {e}")
        return
    
    print(f"Opening dashboard window with auto-login...")
    
    # Determine icon path (works for both script and frozen exe)
    if getattr(sys, 'frozen', False):
        icon_path = os.path.join(sys._MEIPASS, 'icon.png')
    else:
        icon_path = os.path.join(application_path, 'icon.png')
    
    # Create and show window with icon
    webview.create_window(
        "CyberShield XDR",
        login_url,
        width=1200,
        height=800,
        resizable=True,
        text_select=True
    )
    
    # Start webview with icon if available
    if os.path.exists(icon_path):
        webview.start(icon=icon_path)
    else:
        webview.start()


def show_alert_window():
    """Show single consolidated alert window using tkinter."""
    try:
        import tkinter as tk
        from tkinter import ttk, scrolledtext
        
        root = tk.Tk()
        root.title("CyberShield XDR - Security Alerts")
        root.geometry("600x400")
        
        # Create main frame
        main_frame = ttk.Frame(root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # Title
        title_label = ttk.Label(main_frame, text="Security Alerts", font=('Arial', 14, 'bold'))
        title_label.grid(row=0, column=0, columnspan=2, pady=(0, 10))
        
        # Alert text area
        alert_text = scrolledtext.ScrolledText(main_frame, width=70, height=20, wrap=tk.WORD)
        alert_text.grid(row=1, column=0, columnspan=2, pady=(0, 10))
        
        # Add sample alert
        alert_text.insert(tk.END, "CyberShield XDR is monitoring your system.\n\n")
        alert_text.insert(tk.END, "Alerts will appear here when threats are detected.\n\n")
        alert_text.insert(tk.END, "Status: Monitoring Active (Demo Mode)\n")
        alert_text.config(state=tk.DISABLED)
        
        # Buttons
        btn_frame = ttk.Frame(main_frame)
        btn_frame.grid(row=2, column=0, columnspan=2)
        
        ttk.Button(btn_frame, text="Close", command=root.destroy).pack(side=tk.LEFT, padx=5)
        
        root.mainloop()
    except Exception as e:
        print(f"Alert window error: {e}")


def main():
    """Main entry point for CyberShield XDR."""
    print("=" * 70)
    print("CyberShield XDR - CVE-Aware Extended Detection and Response System")
    print("=" * 70)
    print()
    
    # Ensure data directories exist
    try:
        AppPaths.ensure_dirs()
        print(f"[OK] Data directory: {AppPaths.data_dir()}")
    except Exception as e:
        print(f"[ERROR] Failed to create data directories: {e}")
        return 1
    
    # Load configuration
    cfg = Config()
    print(f"[OK] Configuration loaded (dry_run: {cfg.dry_run})")
    
    # Initialize database
    try:
        db = Database(cfg.db_path)
        print(f"[OK] Database: {cfg.db_path}")
    except Exception as e:
        print(f"[ERROR] Database initialization failed: {e}")
        return 1
    
    # Determine mode
    mode = "demo" if "--demo" in sys.argv else "live"
    
    # Create engine components
    cve_intel = CVEIntelligence(cfg, db)
    response_engine = ResponseEngine(cfg, db)
    
    # Create simulator for demo mode
    simulator = None
    if mode == "demo":
        simulator = Simulator(cfg, None, seed=42)
        print(f"[OK] Demo mode enabled (simulated events)")
    else:
        print(f"[OK] Live monitoring mode")
    
    # Create and start engine
    engine = Engine(cfg, db, cve_intel, response_engine, mode,
                   Simulator.services if mode == "demo" else None)
    
    if simulator:
        simulator.callback = engine.submit
    
    engine.start()
    print(f"[OK] Monitoring engine started")
    
    # Create Flask app
    app = create_app(engine, cfg, simulator)
    
    # Start alert window in separate thread
    alert_thread = threading.Thread(target=show_alert_window, daemon=True)
    alert_thread.start()
    print(f"[OK] Alert window opened")
    
    print()
    print("=" * 70)
    print(f"Dashboard: Starting in pywebview window...")
    print(f"Mode: {mode.upper()}")
    print(f"Dry-run: {cfg.dry_run} (responses are logged, not executed)")
    print("=" * 70)
    print()
    
    # Start Flask server in background thread
    def run_flask():
        app.run(host="127.0.0.1", port=5000, debug=False, use_reloader=False, threaded=True)
    
    flask_thread = threading.Thread(target=run_flask, daemon=True)
    flask_thread.start()
    
    try:
        # Open dashboard in pywebview window (blocking call)
        open_dashboard_window(port=5000)
    except KeyboardInterrupt:
        print("\n\nShutting down...")
    except Exception as e:
        print(f"\nError: {e}")
    finally:
        engine.stop()
        db.close()
        print("CyberShield XDR stopped.")
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
