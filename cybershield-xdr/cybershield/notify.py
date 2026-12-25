"""Alert manager: decides when to show alerts and coordinates notifications."""
from __future__ import annotations
import threading
import time
import queue
from dataclasses import dataclass, field
from typing import Optional
from .models import Event, Domain


@dataclass
class AlertItem:
    """Represents a grouped alert in the UI."""
    incident_id: str
    first_event: Event
    count: int = 1
    last_ts: float = field(default_factory=time.time)
    dismissed: bool = False


class AlertManager:
    """Manages a single alert window with grouped incidents."""

    def __init__(self, response_engine, cfg, db):
        self._response = response_engine
        self._cfg = cfg
        self._db = db
        
        # UI state (accessed only from UI thread)
        self._alerts: dict[str, AlertItem] = {}  # incident_id -> AlertItem
        self._ui_queue: queue.Queue = queue.Queue()
        self._ui_thread: Optional[threading.Thread] = None
        self._ui_lock = threading.Lock()
        self._window = None
        self._muted_until: float = 0.0
        
        # Notification rate limiting
        self._last_notification: float = 0.0
        self._notification_lock = threading.Lock()

    # ---- public API called by Engine ----------------------------------------

    def should_alert(self, event: Event, db) -> bool:
        """True iff (correlated OR Critical band) AND not already alerted."""
        if event.level != "Critical" and event.band != "Critical":
            return False
        incident_id = (event.correlated_with[0]
                       if event.correlated_with else event.id)
        return not db.was_alerted(incident_id)

    def mark_alerted(self, event: Event, db) -> None:
        incident_id = (event.correlated_with[0]
                       if event.correlated_with else event.id)
        db.mark_alerted(incident_id)

    def fire(self, event: Event) -> None:
        """Add alert to the single window; send rate-limited notification."""
        # Check if muted
        if time.time() < self._muted_until:
            return
        
        # Group by incident or by (kind, source, exe) within 5 minutes
        incident_id = (event.correlated_with[0]
                       if event.correlated_with else event.id)
        
        # Check for recent duplicates (same kind, source, exe within 5 min)
        group_key = self._get_group_key(event)
        existing = self._find_recent_group(group_key, event)
        
        if existing:
            # Increment counter instead of adding new row
            self._ui_queue.put(("increment", existing, event))
        else:
            # New alert
            self._ui_queue.put(("add", incident_id, event))
        
        # Rate-limited notification
        self._maybe_send_notification(event)
        
        # Ensure UI thread is running
        self._ensure_ui_thread()

    def _get_group_key(self, event: Event) -> tuple:
        """Generate grouping key for duplicate detection."""
        exe = event.detail.get("exe", "")
        return (event.kind.value, event.source, exe)

    def _find_recent_group(self, group_key: tuple, event: Event) -> Optional[str]:
        """Find existing alert with same group key within 5 minutes."""
        cutoff = time.time() - 300  # 5 minutes
        for incident_id, item in self._alerts.items():
            if (not item.dismissed and 
                item.last_ts >= cutoff and
                self._get_group_key(item.first_event) == group_key):
                return incident_id
        return None

    # ---- notification rate limiting ------------------------------------------

    def _maybe_send_notification(self, event: Event) -> None:
        """Send Windows notification at most once per 30 seconds."""
        with self._notification_lock:
            now = time.time()
            if now - self._last_notification >= 30:
                self._send_native(event)
                self._last_notification = now

    def _send_native(self, event: Event) -> None:
        try:
            import plyer
            # Count pending alerts
            count = sum(1 for a in self._alerts.values() if not a.dismissed)
            if count > 1:
                message = f"{count} alerts — most recent: {event.kind.value}"
            else:
                message = (f"{event.kind.value} from {event.source}  "
                           f"risk {event.risk:.2f}  [{event.band}]")
            plyer.notification.notify(
                title="CyberShield Alert",
                message=message,
                app_name="CyberShield XDR",
                timeout=10)
        except Exception:
            pass

    # ---- single UI thread ----------------------------------------------------

    def _ensure_ui_thread(self) -> None:
        """Start UI thread if not already running."""
        with self._ui_lock:
            if self._ui_thread is None or not self._ui_thread.is_alive():
                self._ui_thread = threading.Thread(
                    target=self._ui_loop, daemon=True, name="alert-ui")
                self._ui_thread.start()

    def _ui_loop(self) -> None:
        """Main UI thread: processes queue and maintains single window."""
        try:
            import tkinter as tk
            from tkinter import ttk, messagebox
            import webbrowser
        except Exception as e:
            # No tkinter available (headless or missing)
            print(f"Alert UI not available: {e}")
            return

        try:

            # Create window
            root = tk.Tk()
            root.title("CyberShield Alerts")
            root.geometry("900x500")
            root.protocol("WM_DELETE_WINDOW", lambda: root.withdraw())
            self._window = root

            # Top frame: buttons
            top = tk.Frame(root)
            top.pack(fill="x", padx=8, pady=8)
            
            tk.Button(top, text="Dismiss All",
                      command=lambda: self._dismiss_all(root)).pack(side="left", padx=4)
            tk.Button(top, text="Mute for 1 hour",
                      command=lambda: self._mute_for_hour(root)).pack(side="left", padx=4)
            tk.Label(top, text="Click row to show details",
                     fg="gray").pack(side="right", padx=4)

            # Treeview: columns
            tree = ttk.Treeview(root, columns=(
                "risk", "kind", "source", "count", "time"), show="headings", selectmode="browse")
            tree.heading("risk", text="Risk")
            tree.heading("kind", text="Detection")
            tree.heading("source", text="Source")
            tree.heading("count", text="Count")
            tree.heading("time", text="Time")
            tree.column("risk", width=80)
            tree.column("kind", width=200)
            tree.column("source", width=200)
            tree.column("count", width=80)
            tree.column("time", width=160)
            tree.pack(fill="both", expand=True, padx=8, pady=(0, 8))

            # Detail frame
            detail_frame = tk.Frame(root)
            detail_frame.pack(fill="x", padx=8, pady=(0, 8))
            
            detail_text = tk.Text(detail_frame, height=6, state="disabled")
            detail_text.pack(fill="x", side="top")
            
            action_frame = tk.Frame(detail_frame)
            action_frame.pack(fill="x", pady=(4, 0))

            # Selection handler
            def on_select(e):
                sel = tree.selection()
                if not sel:
                    return
                incident_id = sel[0]
                item = self._alerts.get(incident_id)
                if not item:
                    return
                
                event = item.first_event
                detail_text.config(state="normal")
                detail_text.delete("1.0", "end")
                detail_text.insert("1.0",
                    f"Detection:  {event.kind.value}\n"
                    f"Source:     {event.source}\n"
                    f"PID:        {event.detail.get('pid', 'N/A')}\n"
                    f"Path:       {event.detail.get('exe', 'N/A')}\n"
                    f"Risk:       {event.risk:.2f}  [{event.band}]\n"
                    f"Time:       {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(event.ts))}")
                detail_text.config(state="disabled")
                
                # Clear action buttons
                for w in action_frame.winfo_children():
                    w.destroy()
                
                # Action buttons for selected row
                def on_action():
                    verb = ("Block IP" if event.domain == Domain.NETWORK
                            else "Kill Process")
                    if not messagebox.askyesno(
                            "Confirm", f"{verb}?\n\n{event.source}", parent=root):
                        return
                    action, detail = self._response.confirm_action(event)
                    if action == "dry-run":
                        messagebox.showinfo("Dry Run",
                                            "Dry run — no change was made.", parent=root)
                    else:
                        messagebox.showinfo("Done", detail, parent=root)
                    self._dismiss_item(tree, incident_id)
                
                def on_always_allow():
                    exe = event.detail.get("exe", "")
                    if exe:
                        self._db.add_path_allowlist(
                            exe, note="user: always allow via alert window")
                    self._dismiss_item(tree, incident_id)
                
                action_label = ("Block IP" if event.domain == Domain.NETWORK
                                else "Kill Process")
                tk.Button(action_frame, text=action_label, command=on_action).pack(
                    side="left", padx=4)
                tk.Button(action_frame, text="Dismiss",
                          command=lambda: self._dismiss_item(tree, incident_id)).pack(
                          side="left", padx=4)
                if event.domain == Domain.HOST:
                    tk.Button(action_frame, text="Always Allow",
                              command=on_always_allow).pack(side="left", padx=4)
                tk.Button(action_frame, text="Details",
                          command=lambda: webbrowser.open(
                              f"http://127.0.0.1:{self._cfg.port}/#event-{event.id}")
                          ).pack(side="left", padx=4)
            
            tree.bind("<<TreeviewSelect>>", on_select)

            # Process queue
            def process_queue():
                try:
                    while True:
                        cmd, *args = self._ui_queue.get_nowait()
                        if cmd == "add":
                            incident_id, event = args
                            item = AlertItem(incident_id, event, 1, event.ts)
                            self._alerts[incident_id] = item
                            self._refresh_tree(tree)
                            if not root.winfo_viewable():
                                root.deiconify()
                        elif cmd == "increment":
                            incident_id, event = args
                            if incident_id in self._alerts:
                                self._alerts[incident_id].count += 1
                                self._alerts[incident_id].last_ts = event.ts
                                self._refresh_tree(tree)
                except queue.Empty:
                    pass
                root.after(100, process_queue)
            
            process_queue()
            root.mainloop()
        except Exception as e:
            # Log error but don't crash
            print(f"Alert window error: {e}")
            import traceback
            traceback.print_exc()

    def _refresh_tree(self, tree) -> None:
        """Refresh treeview: sort by risk (desc), then time (desc)."""
        # Clear
        for item in tree.get_children():
            tree.delete(item)
        
        # Sort: by risk desc, then time desc
        items = [(a.first_event.risk, a.last_ts, iid, a)
                 for iid, a in self._alerts.items() if not a.dismissed]
        items.sort(key=lambda x: (-x[0], -x[1]))
        
        # Insert
        for _, _, iid, alert_item in items:
            e = alert_item.first_event
            tree.insert("", "end", iid=iid, values=(
                f"{e.risk:.2f}",
                e.kind.value,
                e.source,
                alert_item.count,
                time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(alert_item.last_ts))
            ))

    def _dismiss_item(self, tree, incident_id: str) -> None:
        """Mark item as dismissed and remove from tree."""
        if incident_id in self._alerts:
            self._alerts[incident_id].dismissed = True
        self._refresh_tree(tree)

    def _dismiss_all(self, root) -> None:
        """Dismiss all alerts."""
        for item in self._alerts.values():
            item.dismissed = True
        root.withdraw()

    def _mute_for_hour(self, root) -> None:
        """Mute alerts for 1 hour."""
        self._muted_until = time.time() + 3600
        root.withdraw()
