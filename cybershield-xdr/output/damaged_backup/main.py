#!/usr/bin/env python
"""CyberShield XDR main entry point."""
import sys
import time
from pathlib import Path
from config import Config
from cybershield.database import Database
from cybershield.engine import Engine
from cybershield.cve.lookup import CVEIntelligence
from cybershield.response import ResponseEngine
from cybershield.simulator import Simulator
from cybershield.paths import AppPaths
from cybershield.dashboard.app import create_app


def main():
    """Start the CyberShield XDR engine and dashboard."""
    # Ensure data directories exist
    AppPaths.ensure_dirs()
    
    # Load configuration
    cfg = Config()
    cfg.db_path = str(AppPaths.db_path())
    
    # Initialize database
    db = Database(cfg.db_path)
    
    # Create engine components
    cve_intel = CVEIntelligence(cfg, db)
    response_engine = ResponseEngine(cfg, db)
    
    # Determine mode from command line args
    mode = "live"
    simulator = None
    
    if len(sys.argv) > 1:
        if sys.argv[1] in ("demo", "simulate"):
            mode = sys.argv[1]
            simulator = Simulator(cfg, None, seed=42)
    
    # Create and start engine
    engine = Engine(cfg, db, cve_intel, response_engine, mode, 
                   Simulator.services if mode in ("demo", "simulate") else None)
    
    if simulator:
        simulator.callback = engine.submit
    
    engine.start()
    
    # Create Flask app
    app = create_app(engine, cfg, simulator)
    
    print(f"CyberShield XDR starting in {mode} mode...")
    print(f"Dashboard: http://127.0.0.1:5000")
    
    try:
        app.run(host="127.0.0.1", port=5000, debug=False)
    except KeyboardInterrupt:
        print("\nShutting down...")
    finally:
        engine.stop()
        db.close()


if __name__ == "__main__":
    main()
