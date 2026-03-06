#!/usr/bin/env python3
"""
╔══════════════════════════════════════════════════════════════╗
║           💰 EXPENSEIQ — SMART EXPENSE TRACKER              ║
╠══════════════════════════════════════════════════════════════╣
║  A full-featured, professional expense tracking app          ║
║  with AI insights, analytics, and gamification              ║
╚══════════════════════════════════════════════════════════════╝

HOW TO RUN:
  1. Install dependencies:
     pip install flask pandas openpyxl reportlab python-dateutil

  2. Run the app:
     python run.py
     OR
     python app.py

  3. Open browser: http://localhost:5000

DEMO CREDENTIALS:
  Email:    demo@example.com
  Password: demo123

FEATURES:
  ✅ Smart auto-categorization (Swiggy→Food, Uber→Travel, etc.)
  ✅ Budget alerts at 80% and 100% threshold
  ✅ AI spending insights and saving suggestions
  ✅ Investment tracking + suggestions (SIP, MF, FD, etc.)
  ✅ Interactive analytics dashboard (5 chart types)
  ✅ Search & filter expenses (date, category, amount, payment)
  ✅ Recurring expense automation (Netflix, rent, etc.)
  ✅ Multi-account support (Cash, Bank, Credit Card, UPI)
  ✅ Gamified badges and saving challenges
  ✅ Expense prediction based on trends
  ✅ Export to CSV, Excel, and PDF
  ✅ Dark/Light mode toggle
  ✅ SQLite database (no setup needed)

DATABASE: expense_tracker.db (auto-created on first run)
"""

import subprocess
import sys
import os

def check_deps():
    required = ['flask', 'pandas', 'openpyxl', 'reportlab', 'dateutil']
    missing = []
    for pkg in required:
        try:
            __import__(pkg.split('.')[0])
        except ImportError:
            missing.append(pkg)
    if missing:
        print(f"⚠️  Missing packages: {', '.join(missing)}")
        print("   Run: pip install flask pandas openpyxl reportlab python-dateutil")
        sys.exit(1)

if __name__ == '__main__':
    check_deps()
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    from app import app, init_db
    init_db()
    print("\n" + "="*60)
    print("  💰 EXPENSEIQ — STARTING!")
    print("="*60)
    print("  🌐 Open: http://localhost:5000")
    print("  👤 Demo: demo@example.com / demo123")
    print("  📊 All 15 advanced features included!")
    print("="*60 + "\n")
    app.run(debug=False, port=5000, host='0.0.0.0')