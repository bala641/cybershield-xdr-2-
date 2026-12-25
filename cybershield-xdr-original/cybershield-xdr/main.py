#!/usr/bin/env python3
"""CyberShield XDR command line.

  python main.py --simulate                 safe demo, dashboard at http://127.0.0.1:5000
  python main.py --live                     real capture, dry-run (logs only)
  python main.py --live --no-dry-run --i-understand-risks     real blocking/killing (admin/root)
  python main.py --simulate --online-cve    use live NVD + EPSS + KEV data
  python main.py --unblock 203.0.113.9      remove a firewall rule CyberShield added
"""
from __future__ import annotations
import argparse
import os
import sys
import threading
import time

from config import Config
from cybershield.database import Database
from cybershield.cve.lookup import CVEIntelligence
from cybershield.response import ResponseEngine
from cybershield.engine import Engine
from cybershield.simulator import Simulator
from cybershield.sensors.software import SoftwareResolver


def is_admin() -> bool:
    try:
        if os.name == "nt":
            import ctypes
            return bool(ctypes.windll.shell32.IsUserAnAdmin())
        return os.geteuid() == 0
    except Exception:
        return False


def parse(argv=None):
    p = argparse.ArgumentParser(description="CyberShield XDR")
    m = p.add_mutually_exclusive_group()
    m.add_argument("--simulate", action="store_true", help="synthetic attacks, nothing real (default)")
    m.add_argument("--live", action="store_true", help="capture real packets and inspect real processes")
    p.add_argument("--no-dry-run", action="store_true", help="actually block IPs / terminate processes")
    p.add_argument("--i-understand-risks", action="store_true", help="required together with --no-dry-run")
    p.add_argument("--online-cve", action="store_true", help="query NVD, EPSS and CISA KEV (needs internet)")
    p.add_argument("--nvd-api-key", default=None, help="NVD API key (or set NVD_API_KEY); raises the rate limit")
    p.add_argument("--host", default=None); p.add_argument("--port", type=int, default=None)
    p.add_argument("--db", default=None); p.add_argument("--interface", default=None)
    p.add_argument("--no-dashboard", action="store_true")
    p.add_argument("--duration", type=float, default=0, help="run N seconds then exit (headless demos)")
    p.add_argument("--seed", type=int, default=None, help="random seed for the simulator")
    p.add_argument("--unblock", metavar="IP", help="remove a CyberShield firewall rule and exit")
    return p.parse_args(argv)


def build(args):
    cfg = Config()
    if args.host: cfg.host = args.host
    if args.port: cfg.port = args.port
    mode_name = "live" if args.live else "simulate"
    # One database per mode by default, so simulated events never mix with real ones.
    cfg.db_path = args.db or f"cybershield_{mode_name}.db"
    if args.interface: cfg.interface = args.interface
    if args.nvd_api_key: cfg.nvd_api_key = args.nvd_api_key
    cfg.cve_mode = "online" if args.online_cve else "offline"
    cfg.dry_run = not args.no_dry_run
    mode = "live" if args.live else "simulate"
    db = Database(cfg.db_path)
    cve = CVEIntelligence(cfg, db)
    response = ResponseEngine(cfg, db)
    return cfg, db, cve, response, mode


def main(argv=None) -> int:
    args = parse(argv)
    cfg, db, cve, response, mode = build(args)

    if args.unblock:
        ok, msg = response.unblock_ip(args.unblock)
        print(msg)
        return 0 if ok else 1
    if args.no_dry_run and not args.i_understand_risks:
        print("Refusing to act on real systems without --i-understand-risks.\n"
              "Active response edits your firewall and terminates processes. Test with dry-run first.")
        return 2
    if args.no_dry_run and mode == "simulate":
        print("Note: simulation never touches the system, so --no-dry-run has no effect here.")
        cfg.dry_run = True

    sensors, simulator, sensor_errors = [], None, []
    if mode == "live":
        from cybershield.sensors.network_sensor import LiveNetworkSensor
        from cybershield.sensors.system_sensor import LiveSystemSensor, listening_services
        resolver = SoftwareResolver(cfg.software_inventory_path)
        engine = Engine(cfg, db, cve, response, mode, lambda: listening_services(resolver))
        if not is_admin():
            print("Warning: not running as administrator/root. Packet capture and process control may fail.")
        sensors = [LiveNetworkSensor(cfg, engine.submit), LiveSystemSensor(cfg, engine.submit, resolver)]
        if not cfg.dry_run:
            print("!! ACTIVE RESPONSE IS ON: matching threats will be blocked or terminated. !!")
    else:
        engine = Engine(cfg, db, cve, response, mode, Simulator.services)
        simulator = Simulator(cfg, engine.submit, seed=args.seed)

    engine.start()
    for s in sensors:
        s.start()
    if simulator:
        simulator.start()

    def extra_status():
        errs = [s.error for s in sensors if getattr(s, "error", None)]
        return {"sensor_errors": errs}

    server = None
    if not args.no_dashboard:
        from werkzeug.serving import make_server
        from cybershield.dashboard.app import create_app
        app = create_app(engine, cfg, simulator, extra_status)
        server = make_server(cfg.host, cfg.port, app, threaded=True)
        threading.Thread(target=server.serve_forever, daemon=True, name="dashboard").start()
        print(f"CyberShield XDR ({mode}, {'dry-run' if cfg.dry_run else 'ACTIVE'}, CVE: {cfg.cve_mode})")
        print(f"Dashboard: http://{cfg.host}:{cfg.port}   (Ctrl+C to stop)")

    try:
        end = time.time() + args.duration if args.duration else None
        while end is None or time.time() < end:
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        if simulator: simulator.stop()
        for s in sensors: s.stop()
        engine.drain(3)
        engine.stop()
        if server: server.shutdown()
        st = db.stats()
        print(f"Stopped. {st['total']} events logged to {cfg.db_path}.")
        db.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
