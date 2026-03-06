from flask import Flask, render_template, request, jsonify, send_file, redirect, url_for, session
import sqlite3
import json
import hashlib
import os
import io
import csv
import random
from datetime import datetime, timedelta, date
from dateutil.relativedelta import relativedelta
import pandas as pd
from reportlab.lib.pagesizes import letter, A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, HRFlowable
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
import warnings
warnings.filterwarnings('ignore')

app = Flask(__name__)
app.secret_key = 'expense_tracker_secret_2026'

DB_PATH = os.path.join(os.path.dirname(__file__), 'expense_tracker.db')

# ─────────────────────────────────────────────
# KEYWORD → CATEGORY AUTO-CLASSIFICATION
# ─────────────────────────────────────────────
CATEGORY_KEYWORDS = {
    'Food': ['swiggy', 'zomato', 'mcdonald', 'kfc', 'pizza', 'burger', 'restaurant', 'cafe',
             'dominos', 'subway', 'biryani', 'grocery', 'bigbasket', 'blinkit', 'dunzo', 'food', 'eat',
             'lunch', 'dinner', 'breakfast', 'snack', 'chai', 'tea', 'coffee', 'zepto'],
    'Travel': ['uber', 'ola', 'rapido', 'bus', 'metro', 'train', 'flight', 'airline', 'indigo',
               'spicejet', 'airasia', 'petrol', 'fuel', 'toll', 'irctc', 'travel', 'taxi', 'cab',
               'makemytrip', 'goibibo', 'yatra', 'auto', 'rickshaw', 'parking'],
    'Shopping': ['amazon', 'flipkart', 'myntra', 'ajio', 'meesho', 'nykaa', 'snapdeal', 'shop',
                 'mall', 'clothes', 'shoes', 'fashion', 'dress', 'shirt', 'pant', 'tshirt', 'buy',
                 'purchase', 'market', 'bazar', 'croma', 'reliance digital', 'vijay sales'],
    'Bills': ['electricity', 'water', 'gas', 'internet', 'wifi', 'broadband', 'phone', 'mobile',
              'recharge', 'bill', 'utility', 'maintenance', 'rent', 'emi', 'loan', 'insurance',
              'airtel', 'jio', 'vodafone', 'bsnl', 'act fibernet', 'tax', 'itr'],
    'Entertainment': ['netflix', 'amazon prime', 'hotstar', 'disney', 'spotify', 'gaana', 'youtube',
                      'prime video', 'zee5', 'sonyliv', 'movie', 'cinema', 'pvr', 'inox', 'concert',
                      'game', 'gaming', 'steam', 'play station', 'xbox', 'party', 'club', 'bar',
                      'pub', 'event', 'show', 'ticket', 'bookmyshow'],
    'Investment': ['mutual fund', 'sip', 'stocks', 'shares', 'zerodha', 'groww', 'upstox',
                   'fd', 'fixed deposit', 'nps', 'ppf', 'gold', 'crypto', 'bitcoin', 'invest',
                   'portfolio', 'dividend', 'ipo', 'trading', 'demat', 'elss', 'rd'],
    'Health': ['hospital', 'doctor', 'medicine', 'pharmacy', 'medical', 'clinic', 'lab', 'test',
               'health', 'gym', 'fitness', 'yoga', 'wellness', 'pharmeasy', '1mg', 'netmeds',
               'apollo', 'fortis', 'manipal', 'dentist', 'eyecare', 'physiotherapy'],
    'Education': ['course', 'udemy', 'coursera', 'book', 'stationery', 'school', 'college',
                  'tuition', 'coaching', 'fees', 'exam', 'study', 'skillshare', 'byju', 'unacademy'],
}

CATEGORY_ICONS = {
    'Food': '🍔', 'Travel': '🚕', 'Shopping': '🛍️', 'Bills': '💡',
    'Entertainment': '🎬', 'Investment': '📈', 'Health': '💊',
    'Education': '📚', 'Other': '📦'
}

CATEGORY_COLORS = {
    'Food': '#FF6B6B', 'Travel': '#4ECDC4', 'Shopping': '#45B7D1',
    'Bills': '#F7DC6F', 'Entertainment': '#BB8FCE', 'Investment': '#52BE80',
    'Health': '#F0B27A', 'Education': '#85C1E9', 'Other': '#AEB6BF'
}

PAYMENT_METHODS = ['Cash', 'UPI', 'Credit Card', 'Debit Card', 'Net Banking', 'Wallet']

RECURRING_TEMPLATES = [
    {'name': 'Netflix', 'amount': 649, 'category': 'Entertainment', 'payment_method': 'Credit Card'},
    {'name': 'Spotify', 'amount': 119, 'category': 'Entertainment', 'payment_method': 'UPI'},
    {'name': 'Amazon Prime', 'amount': 299, 'category': 'Entertainment', 'payment_method': 'Credit Card'},
    {'name': 'Rent', 'amount': 15000, 'category': 'Bills', 'payment_method': 'Net Banking'},
    {'name': 'Internet Bill', 'amount': 999, 'category': 'Bills', 'payment_method': 'UPI'},
    {'name': 'Gym Membership', 'amount': 1500, 'category': 'Health', 'payment_method': 'UPI'},
    {'name': 'SIP Investment', 'amount': 5000, 'category': 'Investment', 'payment_method': 'Net Banking'},
]

BADGES = [
    {'id': 'first_save', 'name': 'First Step', 'icon': '🌱', 'desc': 'Added your first expense', 'threshold': 1, 'type': 'expense_count'},
    {'id': 'bronze_saver', 'name': 'Bronze Saver', 'icon': '🥉', 'desc': 'Saved ₹10,000 total', 'threshold': 10000, 'type': 'total_savings'},
    {'id': 'silver_saver', 'name': 'Silver Saver', 'icon': '🥈', 'desc': 'Saved ₹25,000 total', 'threshold': 25000, 'type': 'total_savings'},
    {'id': 'gold_saver', 'name': 'Gold Saver', 'icon': '🥇', 'desc': 'Saved ₹50,000 total', 'threshold': 50000, 'type': 'total_savings'},
    {'id': 'budget_master', 'name': 'Budget Master', 'icon': '🎯', 'desc': 'Stayed under budget for a month', 'threshold': 1, 'type': 'under_budget'},
    {'id': 'tracker_pro', 'name': 'Tracker Pro', 'icon': '📊', 'desc': 'Logged 50 expenses', 'threshold': 50, 'type': 'expense_count'},
    {'id': 'century', 'name': 'Century Club', 'icon': '💯', 'desc': 'Logged 100 expenses', 'threshold': 100, 'type': 'expense_count'},
    {'id': 'investor', 'name': 'Smart Investor', 'icon': '📈', 'desc': 'Made 5 investments', 'threshold': 5, 'type': 'investment_count'},
]

# ─────────────────────────────────────────────
# DATABASE SETUP
# ─────────────────────────────────────────────
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    c = conn.cursor()
    c.executescript('''
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            monthly_income REAL DEFAULT 0,
            currency TEXT DEFAULT 'INR',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS expenses (
            expense_id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            category TEXT NOT NULL,
            amount REAL NOT NULL,
            date TEXT NOT NULL,
            payment_method TEXT DEFAULT 'Cash',
            description TEXT,
            account TEXT DEFAULT 'Main',
            is_recurring INTEGER DEFAULT 0,
            tags TEXT DEFAULT '',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(user_id)
        );

        CREATE TABLE IF NOT EXISTS budgets (
            budget_id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            category TEXT NOT NULL,
            limit_amount REAL NOT NULL,
            month TEXT NOT NULL,
            UNIQUE(user_id, category, month),
            FOREIGN KEY (user_id) REFERENCES users(user_id)
        );

        CREATE TABLE IF NOT EXISTS investments (
            investment_id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            type TEXT NOT NULL,
            amount REAL NOT NULL,
            date TEXT NOT NULL,
            notes TEXT,
            FOREIGN KEY (user_id) REFERENCES users(user_id)
        );

        CREATE TABLE IF NOT EXISTS recurring_expenses (
            recurring_id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            amount REAL NOT NULL,
            category TEXT NOT NULL,
            payment_method TEXT DEFAULT 'UPI',
            day_of_month INTEGER DEFAULT 1,
            active INTEGER DEFAULT 1,
            last_added TEXT,
            FOREIGN KEY (user_id) REFERENCES users(user_id)
        );

        CREATE TABLE IF NOT EXISTS accounts (
            account_id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            type TEXT DEFAULT 'Bank',
            balance REAL DEFAULT 0,
            FOREIGN KEY (user_id) REFERENCES users(user_id)
        );

        CREATE TABLE IF NOT EXISTS user_badges (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            badge_id TEXT NOT NULL,
            earned_at TEXT DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(user_id, badge_id)
        );

        CREATE TABLE IF NOT EXISTS challenges (
            challenge_id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            description TEXT,
            target_amount REAL,
            current_amount REAL DEFAULT 0,
            start_date TEXT,
            end_date TEXT,
            status TEXT DEFAULT 'active',
            FOREIGN KEY (user_id) REFERENCES users(user_id)
        );
    ''')
    conn.commit()
    conn.close()

# ─────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────
def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

def auto_categorize(description):
    desc_lower = description.lower()
    for category, keywords in CATEGORY_KEYWORDS.items():
        for kw in keywords:
            if kw in desc_lower:
                return category
    return 'Other'

def get_current_user():
    if 'user_id' not in session:
        return None
    conn = get_db()
    user = conn.execute('SELECT * FROM users WHERE user_id=?', (session['user_id'],)).fetchone()
    conn.close()
    return user

def check_and_award_badges(user_id):
    conn = get_db()
    expenses = conn.execute('SELECT * FROM expenses WHERE user_id=?', (user_id,)).fetchall()
    investments = conn.execute('SELECT * FROM investments WHERE user_id=?', (user_id,)).fetchall()
    user = conn.execute('SELECT * FROM users WHERE user_id=?', (user_id,)).fetchone()
    
    total_expenses = sum(e['amount'] for e in expenses)
    monthly_income = user['monthly_income'] or 0
    months_tracked = len(set(e['date'][:7] for e in expenses)) if expenses else 0
    savings = monthly_income * months_tracked - total_expenses
    
    new_badges = []
    for badge in BADGES:
        existing = conn.execute('SELECT 1 FROM user_badges WHERE user_id=? AND badge_id=?',
                                (user_id, badge['id'])).fetchone()
        if existing:
            continue
        earned = False
        if badge['type'] == 'expense_count' and len(expenses) >= badge['threshold']:
            earned = True
        elif badge['type'] == 'total_savings' and savings >= badge['threshold']:
            earned = True
        elif badge['type'] == 'investment_count' and len(investments) >= badge['threshold']:
            earned = True
        if earned:
            conn.execute('INSERT OR IGNORE INTO user_badges (user_id, badge_id) VALUES (?,?)',
                         (user_id, badge['id']))
            new_badges.append(badge)
    conn.commit()
    conn.close()
    return new_badges

def process_recurring_expenses(user_id):
    conn = get_db()
    today = date.today()
    recurring = conn.execute(
        'SELECT * FROM recurring_expenses WHERE user_id=? AND active=1', (user_id,)
    ).fetchall()
    added = []
    for r in recurring:
        last = r['last_added']
        if last:
            last_date = datetime.strptime(last, '%Y-%m-%d').date()
            if last_date.year == today.year and last_date.month == today.month:
                continue
        if today.day >= r['day_of_month']:
            conn.execute(
                '''INSERT INTO expenses (user_id, category, amount, date, payment_method, description, is_recurring)
                   VALUES (?,?,?,?,?,?,1)''',
                (user_id, r['category'], r['amount'], today.isoformat(),
                 r['payment_method'], r['name'])
            )
            conn.execute(
                'UPDATE recurring_expenses SET last_added=? WHERE recurring_id=?',
                (today.isoformat(), r['recurring_id'])
            )
            added.append(r['name'])
    conn.commit()
    conn.close()
    return added

def get_spending_insights(user_id):
    conn = get_db()
    today = date.today()
    month_start = today.replace(day=1).isoformat()
    last_month_start = (today.replace(day=1) - timedelta(days=1)).replace(day=1).isoformat()
    last_month_end = (today.replace(day=1) - timedelta(days=1)).isoformat()

    expenses_this = conn.execute(
        'SELECT * FROM expenses WHERE user_id=? AND date>=?', (user_id, month_start)
    ).fetchall()
    expenses_last = conn.execute(
        'SELECT * FROM expenses WHERE user_id=? AND date>=? AND date<=?',
        (user_id, last_month_start, last_month_end)
    ).fetchall()
    user = conn.execute('SELECT * FROM users WHERE user_id=?', (user_id,)).fetchone()
    conn.close()

    insights = []
    income = user['monthly_income'] or 0
    total_this = sum(e['amount'] for e in expenses_this)
    total_last = sum(e['amount'] for e in expenses_last)

    # Day of week analysis
    if expenses_this:
        day_spending = {}
        for e in expenses_this:
            try:
                d = datetime.strptime(e['date'], '%Y-%m-%d').strftime('%A')
                day_spending[d] = day_spending.get(d, 0) + e['amount']
            except:
                pass
        if day_spending:
            top_day = max(day_spending, key=day_spending.get)
            insights.append(f"📊 Your highest spending day this month is <b>{top_day}</b> (₹{day_spending[top_day]:,.0f}).")

    # Category comparison
    cat_this = {}
    cat_last = {}
    for e in expenses_this:
        cat_this[e['category']] = cat_this.get(e['category'], 0) + e['amount']
    for e in expenses_last:
        cat_last[e['category']] = cat_last.get(e['category'], 0) + e['amount']
    for cat in cat_this:
        if cat in cat_last and cat_last[cat] > 0:
            pct = ((cat_this[cat] - cat_last[cat]) / cat_last[cat]) * 100
            if abs(pct) >= 20:
                icon = CATEGORY_ICONS.get(cat, '📦')
                direction = 'increased' if pct > 0 else 'decreased'
                insights.append(f"{icon} {cat} spending {direction} by <b>{abs(pct):.0f}%</b> compared to last month.")

    # Month-over-month
    if total_last > 0:
        change = ((total_this - total_last) / total_last) * 100
        if abs(change) >= 10:
            direction = 'up' if change > 0 else 'down'
            insights.append(f"💰 Overall spending is <b>{direction} {abs(change):.0f}%</b> compared to last month.")

    # Future prediction
    if total_this > 0:
        days_elapsed = today.day
        days_in_month = (today.replace(month=today.month % 12 + 1, day=1) - timedelta(days=1)).day if today.month < 12 else 31
        predicted = (total_this / days_elapsed) * days_in_month
        insights.append(f"📉 You may spend <b>₹{predicted:,.0f}</b> this month based on current trends.")

    if not insights:
        insights.append("📊 Keep tracking expenses to get personalized insights!")

    return insights

def get_saving_suggestions(user_id):
    conn = get_db()
    today = date.today()
    month_start = today.replace(day=1).isoformat()
    expenses = conn.execute(
        'SELECT * FROM expenses WHERE user_id=? AND date>=?', (user_id, month_start)
    ).fetchall()
    user = conn.execute('SELECT * FROM users WHERE user_id=?', (user_id,)).fetchone()
    investments = conn.execute(
        'SELECT * FROM investments WHERE user_id=? AND date>=?', (user_id, month_start)
    ).fetchall()
    conn.close()

    suggestions = []
    income = user['monthly_income'] or 0
    total = sum(e['amount'] for e in expenses)
    savings = income - total

    cat_totals = {}
    for e in expenses:
        cat_totals[e['category']] = cat_totals.get(e['category'], 0) + e['amount']

    # Food > 30% income
    food = cat_totals.get('Food', 0)
    if income > 0 and food > income * 0.3:
        save = food * 0.2
        suggestions.append(f"🍔 You spent ₹{food:,.0f} on food. Reducing outside food by 20% could save <b>₹{save:,.0f}</b>/month.")

    # Entertainment > 10% income
    ent = cat_totals.get('Entertainment', 0)
    if income > 0 and ent > income * 0.1:
        suggestions.append(f"🎬 Entertainment costs ₹{ent:,.0f}. Review subscriptions — you might be paying for services you don't use.")

    # Shopping > 20% income
    shop = cat_totals.get('Shopping', 0)
    if income > 0 and shop > income * 0.2:
        suggestions.append(f"🛍️ Shopping expenses (₹{shop:,.0f}) seem high. Try the 24-hour rule before impulse purchases.")

    # Investment suggestions
    if savings > 5000:
        inv_total = sum(i['amount'] for i in investments)
        if inv_total == 0:
            suggestions.append(f"📊 You have ₹{savings:,.0f} available savings. Consider starting a SIP of ₹{min(savings*0.3, 5000):,.0f}/month for long-term growth.")
        if savings > 10000:
            suggestions.append(f"📈 With ₹{savings:,.0f} surplus, allocate: 40% SIP, 30% Emergency Fund, 20% FD, 10% Stocks.")

    if not suggestions:
        if savings > 0:
            suggestions.append(f"✅ Great job! You're on track with ₹{savings:,.0f} saved this month. Keep it up!")
        else:
            suggestions.append("💡 Start by tracking all expenses to identify your biggest spending categories.")

    return suggestions

# ─────────────────────────────────────────────
# ROUTES — AUTH
# ─────────────────────────────────────────────
@app.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        data = request.get_json()
        email = data.get('email', '').strip().lower()
        password = hash_password(data.get('password', ''))
        conn = get_db()
        user = conn.execute('SELECT * FROM users WHERE email=? AND password=?', (email, password)).fetchone()
        conn.close()
        if user:
            session['user_id'] = user['user_id']
            return jsonify({'success': True})
        return jsonify({'success': False, 'message': 'Invalid credentials'})
    return render_template('auth.html')

@app.route('/register', methods=['POST'])
def register():
    data = request.get_json()
    name = data.get('name', '').strip()
    email = data.get('email', '').strip().lower()
    password = hash_password(data.get('password', ''))
    income = float(data.get('income', 0))
    if not name or not email:
        return jsonify({'success': False, 'message': 'Name and email required'})
    conn = get_db()
    try:
        conn.execute('INSERT INTO users (name, email, password, monthly_income) VALUES (?,?,?,?)',
                     (name, email, password, income))
        user_id = conn.execute('SELECT last_insert_rowid()').fetchone()[0]
        # Default accounts
        for acc in [('Cash', 'Cash', 0), ('Main Bank', 'Bank', 0), ('Credit Card', 'Credit Card', 0), ('UPI Wallet', 'UPI', 0)]:
            conn.execute('INSERT INTO accounts (user_id, name, type, balance) VALUES (?,?,?,?)',
                         (user_id, acc[0], acc[1], acc[2]))
        # Default challenge
        conn.execute('''INSERT INTO challenges (user_id, title, description, target_amount, start_date, end_date)
                        VALUES (?,?,?,?,?,?)''',
                     (user_id, 'No-Spend Weekend', 'Avoid all non-essential spending this weekend',
                      500, date.today().isoformat(),
                      (date.today() + timedelta(days=7)).isoformat()))
        conn.commit()
        session['user_id'] = user_id
        return jsonify({'success': True})
    except sqlite3.IntegrityError:
        return jsonify({'success': False, 'message': 'Email already registered'})
    finally:
        conn.close()

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

# ─────────────────────────────────────────────
# ROUTES — MAIN
# ─────────────────────────────────────────────
@app.route('/dashboard')
def dashboard():
    user = get_current_user()
    if not user:
        return redirect(url_for('login'))
    process_recurring_expenses(user['user_id'])
    return render_template('dashboard.html', user=dict(user))

@app.route('/api/dashboard-data')
def api_dashboard_data():
    user = get_current_user()
    if not user:
        return jsonify({'error': 'Unauthorized'}), 401
    uid = user['user_id']
    conn = get_db()
    today = date.today()
    month_start = today.replace(day=1).isoformat()
    last_month_start = (today.replace(day=1) - timedelta(days=1)).replace(day=1).isoformat()
    last_month_end = (today.replace(day=1) - timedelta(days=1)).isoformat()

    expenses_month = conn.execute(
        'SELECT * FROM expenses WHERE user_id=? AND date>=? ORDER BY date DESC',
        (uid, month_start)
    ).fetchall()
    expenses_last = conn.execute(
        'SELECT * FROM expenses WHERE user_id=? AND date>=? AND date<=?',
        (uid, last_month_start, last_month_end)
    ).fetchall()
    budgets = conn.execute(
        'SELECT * FROM budgets WHERE user_id=? AND month=?',
        (uid, today.strftime('%Y-%m'))
    ).fetchall()
    badges = conn.execute('SELECT badge_id FROM user_badges WHERE user_id=?', (uid,)).fetchall()
    accounts = conn.execute('SELECT * FROM accounts WHERE user_id=?', (uid,)).fetchall()
    investments = conn.execute(
        'SELECT * FROM investments WHERE user_id=? ORDER BY date DESC LIMIT 5', (uid,)
    ).fetchall()
    challenges = conn.execute(
        "SELECT * FROM challenges WHERE user_id=? AND status='active'", (uid,)
    ).fetchall()
    conn.close()

    total_this = sum(e['amount'] for e in expenses_month)
    total_last = sum(e['amount'] for e in expenses_last)
    income = user['monthly_income'] or 0
    savings = income - total_this

    cat_totals = {}
    for e in expenses_month:
        cat_totals[e['category']] = cat_totals.get(e['category'], 0) + e['amount']

    budget_alerts = []
    for b in budgets:
        spent = cat_totals.get(b['category'], 0)
        pct = (spent / b['limit_amount'] * 100) if b['limit_amount'] > 0 else 0
        if pct >= 100:
            budget_alerts.append({'category': b['category'], 'pct': pct, 'level': 'danger',
                                   'msg': f"🚨 You've exceeded your {b['category']} budget!"})
        elif pct >= 80:
            budget_alerts.append({'category': b['category'], 'pct': pct, 'level': 'warning',
                                   'msg': f"⚠️ You've used {pct:.0f}% of your {b['category']} budget."})

    weekly = {}
    for e in expenses_month:
        try:
            d = datetime.strptime(e['date'], '%Y-%m-%d')
            week = f"W{d.isocalendar()[1]}"
            weekly[week] = weekly.get(week, 0) + e['amount']
        except:
            pass

    # Last 6 months trend
    monthly_trend = []
    for i in range(5, -1, -1):
        m = (today.replace(day=1) - relativedelta(months=i))
        ms = m.replace(day=1).isoformat()
        me = (m.replace(day=1) + relativedelta(months=1) - timedelta(days=1)).isoformat()
        conn2 = get_db()
        month_exp = conn2.execute(
            'SELECT COALESCE(SUM(amount),0) as total FROM expenses WHERE user_id=? AND date>=? AND date<=?',
            (uid, ms, me)
        ).fetchone()
        conn2.close()
        monthly_trend.append({'month': m.strftime('%b %Y'), 'amount': month_exp['total']})

    earned_badge_ids = [b['badge_id'] for b in badges]
    all_badges_data = []
    for badge in BADGES:
        all_badges_data.append({**badge, 'earned': badge['id'] in earned_badge_ids})

    return jsonify({
        'summary': {
            'total_this_month': total_this,
            'total_last_month': total_last,
            'income': income,
            'savings': savings,
            'expense_count': len(expenses_month),
        },
        'category_breakdown': [
            {'category': k, 'amount': v, 'icon': CATEGORY_ICONS.get(k, '📦'),
             'color': CATEGORY_COLORS.get(k, '#AEB6BF')}
            for k, v in sorted(cat_totals.items(), key=lambda x: -x[1])
        ],
        'recent_expenses': [
            {'id': e['expense_id'], 'category': e['category'], 'amount': e['amount'],
             'date': e['date'], 'description': e['description'], 'payment_method': e['payment_method'],
             'account': e['account'], 'icon': CATEGORY_ICONS.get(e['category'], '📦'),
             'color': CATEGORY_COLORS.get(e['category'], '#AEB6BF')}
            for e in expenses_month[:10]
        ],
        'budget_alerts': budget_alerts,
        'budgets': [
            {'category': b['category'], 'limit': b['limit_amount'],
             'spent': cat_totals.get(b['category'], 0),
             'pct': min((cat_totals.get(b['category'], 0) / b['limit_amount'] * 100) if b['limit_amount'] > 0 else 0, 100)}
            for b in budgets
        ],
        'weekly_trend': [{'week': k, 'amount': v} for k, v in sorted(weekly.items())],
        'monthly_trend': monthly_trend,
        'badges': all_badges_data,
        'accounts': [dict(a) for a in accounts],
        'insights': get_spending_insights(uid),
        'suggestions': get_saving_suggestions(uid),
        'challenges': [dict(c) for c in challenges],
        'categories': list(CATEGORY_ICONS.keys()),
        'payment_methods': PAYMENT_METHODS,
        'category_icons': CATEGORY_ICONS,
        'category_colors': CATEGORY_COLORS,
    })

@app.route('/api/expenses', methods=['GET'])
def api_get_expenses():
    user = get_current_user()
    if not user:
        return jsonify({'error': 'Unauthorized'}), 401
    uid = user['user_id']
    
    start = request.args.get('start')
    end = request.args.get('end')
    category = request.args.get('category')
    min_amt = request.args.get('min_amount')
    max_amt = request.args.get('max_amount')
    payment = request.args.get('payment_method')
    account = request.args.get('account')
    search = request.args.get('search')
    page = int(request.args.get('page', 1))
    per_page = int(request.args.get('per_page', 20))

    query = 'SELECT * FROM expenses WHERE user_id=?'
    params = [uid]
    if start:
        query += ' AND date>=?'; params.append(start)
    if end:
        query += ' AND date<=?'; params.append(end)
    if category:
        query += ' AND category=?'; params.append(category)
    if min_amt:
        query += ' AND amount>=?'; params.append(float(min_amt))
    if max_amt:
        query += ' AND amount<=?'; params.append(float(max_amt))
    if payment:
        query += ' AND payment_method=?'; params.append(payment)
    if account:
        query += ' AND account=?'; params.append(account)
    if search:
        query += ' AND description LIKE ?'; params.append(f'%{search}%')

    count_q = query.replace('SELECT *', 'SELECT COUNT(*)')
    conn = get_db()
    total = conn.execute(count_q, params).fetchone()[0]
    query += ' ORDER BY date DESC, expense_id DESC LIMIT ? OFFSET ?'
    params += [per_page, (page - 1) * per_page]
    expenses = conn.execute(query, params).fetchall()
    conn.close()

    return jsonify({
        'expenses': [
            {'id': e['expense_id'], 'category': e['category'], 'amount': e['amount'],
             'date': e['date'], 'description': e['description'], 'payment_method': e['payment_method'],
             'account': e['account'], 'is_recurring': e['is_recurring'],
             'icon': CATEGORY_ICONS.get(e['category'], '📦'),
             'color': CATEGORY_COLORS.get(e['category'], '#AEB6BF')}
            for e in expenses
        ],
        'total': total,
        'page': page,
        'per_page': per_page,
        'pages': (total + per_page - 1) // per_page
    })

@app.route('/api/expenses', methods=['POST'])
def api_add_expense():
    user = get_current_user()
    if not user:
        return jsonify({'error': 'Unauthorized'}), 401
    uid = user['user_id']
    data = request.get_json()
    
    desc = data.get('description', '')
    category = data.get('category') or auto_categorize(desc)
    amount = float(data.get('amount', 0))
    expense_date = data.get('date', date.today().isoformat())
    payment = data.get('payment_method', 'Cash')
    account = data.get('account', 'Main')

    conn = get_db()
    conn.execute(
        '''INSERT INTO expenses (user_id, category, amount, date, payment_method, description, account)
           VALUES (?,?,?,?,?,?,?)''',
        (uid, category, amount, expense_date, payment, desc, account)
    )
    conn.commit()
    conn.close()

    new_badges = check_and_award_badges(uid)
    return jsonify({'success': True, 'category': category,
                    'icon': CATEGORY_ICONS.get(category, '📦'),
                    'new_badges': new_badges})

@app.route('/api/expenses/<int:expense_id>', methods=['DELETE'])
def api_delete_expense(expense_id):
    user = get_current_user()
    if not user:
        return jsonify({'error': 'Unauthorized'}), 401
    conn = get_db()
    conn.execute('DELETE FROM expenses WHERE expense_id=? AND user_id=?',
                 (expense_id, user['user_id']))
    conn.commit()
    conn.close()
    return jsonify({'success': True})

@app.route('/api/expenses/<int:expense_id>', methods=['PUT'])
def api_edit_expense(expense_id):
    user = get_current_user()
    if not user:
        return jsonify({'error': 'Unauthorized'}), 401
    data = request.get_json()
    conn = get_db()
    conn.execute(
        '''UPDATE expenses SET category=?, amount=?, date=?, payment_method=?, description=?, account=?
           WHERE expense_id=? AND user_id=?''',
        (data['category'], float(data['amount']), data['date'],
         data['payment_method'], data['description'], data.get('account', 'Main'),
         expense_id, user['user_id'])
    )
    conn.commit()
    conn.close()
    return jsonify({'success': True})

@app.route('/api/budgets', methods=['GET', 'POST'])
def api_budgets():
    user = get_current_user()
    if not user:
        return jsonify({'error': 'Unauthorized'}), 401
    uid = user['user_id']
    conn = get_db()
    if request.method == 'POST':
        data = request.get_json()
        month = data.get('month', date.today().strftime('%Y-%m'))
        conn.execute(
            '''INSERT OR REPLACE INTO budgets (user_id, category, limit_amount, month)
               VALUES (?,?,?,?)''',
            (uid, data['category'], float(data['limit_amount']), month)
        )
        conn.commit()
        conn.close()
        return jsonify({'success': True})
    budgets = conn.execute('SELECT * FROM budgets WHERE user_id=? ORDER BY month DESC', (uid,)).fetchall()
    conn.close()
    return jsonify([dict(b) for b in budgets])

@app.route('/api/budgets/<int:budget_id>', methods=['DELETE'])
def api_delete_budget(budget_id):
    user = get_current_user()
    if not user:
        return jsonify({'error': 'Unauthorized'}), 401
    conn = get_db()
    conn.execute('DELETE FROM budgets WHERE budget_id=? AND user_id=?', (budget_id, user['user_id']))
    conn.commit()
    conn.close()
    return jsonify({'success': True})

@app.route('/api/investments', methods=['GET', 'POST'])
def api_investments():
    user = get_current_user()
    if not user:
        return jsonify({'error': 'Unauthorized'}), 401
    uid = user['user_id']
    conn = get_db()
    if request.method == 'POST':
        data = request.get_json()
        conn.execute(
            'INSERT INTO investments (user_id, type, amount, date, notes) VALUES (?,?,?,?,?)',
            (uid, data['type'], float(data['amount']), data.get('date', date.today().isoformat()), data.get('notes', ''))
        )
        conn.commit()
        check_and_award_badges(uid)
        conn.close()
        return jsonify({'success': True})
    investments = conn.execute('SELECT * FROM investments WHERE user_id=? ORDER BY date DESC', (uid,)).fetchall()
    conn.close()
    return jsonify([dict(i) for i in investments])

@app.route('/api/recurring', methods=['GET', 'POST'])
def api_recurring():
    user = get_current_user()
    if not user:
        return jsonify({'error': 'Unauthorized'}), 401
    uid = user['user_id']
    conn = get_db()
    if request.method == 'POST':
        data = request.get_json()
        conn.execute(
            '''INSERT INTO recurring_expenses (user_id, name, amount, category, payment_method, day_of_month)
               VALUES (?,?,?,?,?,?)''',
            (uid, data['name'], float(data['amount']), data['category'],
             data.get('payment_method', 'UPI'), int(data.get('day_of_month', 1)))
        )
        conn.commit()
        conn.close()
        return jsonify({'success': True})
    recurring = conn.execute('SELECT * FROM recurring_expenses WHERE user_id=?', (uid,)).fetchall()
    conn.close()
    return jsonify([dict(r) for r in recurring])

@app.route('/api/recurring/<int:rid>', methods=['DELETE', 'PUT'])
def api_recurring_item(rid):
    user = get_current_user()
    if not user:
        return jsonify({'error': 'Unauthorized'}), 401
    conn = get_db()
    if request.method == 'DELETE':
        conn.execute('DELETE FROM recurring_expenses WHERE recurring_id=? AND user_id=?', (rid, user['user_id']))
    else:
        data = request.get_json()
        conn.execute('UPDATE recurring_expenses SET active=? WHERE recurring_id=? AND user_id=?',
                     (data.get('active', 1), rid, user['user_id']))
    conn.commit()
    conn.close()
    return jsonify({'success': True})

@app.route('/api/accounts', methods=['GET', 'POST'])
def api_accounts():
    user = get_current_user()
    if not user:
        return jsonify({'error': 'Unauthorized'}), 401
    uid = user['user_id']
    conn = get_db()
    if request.method == 'POST':
        data = request.get_json()
        conn.execute('INSERT INTO accounts (user_id, name, type, balance) VALUES (?,?,?,?)',
                     (uid, data['name'], data.get('type', 'Bank'), float(data.get('balance', 0))))
        conn.commit()
        conn.close()
        return jsonify({'success': True})
    accounts = conn.execute('SELECT * FROM accounts WHERE user_id=?', (uid,)).fetchall()
    conn.close()
    return jsonify([dict(a) for a in accounts])

@app.route('/api/categorize', methods=['POST'])
def api_categorize():
    data = request.get_json()
    category = auto_categorize(data.get('description', ''))
    return jsonify({'category': category, 'icon': CATEGORY_ICONS.get(category, '📦')})

@app.route('/api/profile', methods=['PUT'])
def api_update_profile():
    user = get_current_user()
    if not user:
        return jsonify({'error': 'Unauthorized'}), 401
    data = request.get_json()
    conn = get_db()
    conn.execute('UPDATE users SET name=?, monthly_income=? WHERE user_id=?',
                 (data.get('name', user['name']), float(data.get('income', user['monthly_income'] or 0)),
                  user['user_id']))
    conn.commit()
    conn.close()
    return jsonify({'success': True})

@app.route('/api/recurring-templates')
def api_recurring_templates():
    return jsonify(RECURRING_TEMPLATES)

@app.route('/export/csv')
def export_csv():
    user = get_current_user()
    if not user:
        return redirect(url_for('login'))
    conn = get_db()
    expenses = conn.execute(
        'SELECT * FROM expenses WHERE user_id=? ORDER BY date DESC', (user['user_id'],)
    ).fetchall()
    conn.close()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['Date', 'Category', 'Amount (₹)', 'Payment Method', 'Account', 'Description'])
    for e in expenses:
        writer.writerow([e['date'], e['category'], e['amount'], e['payment_method'], e['account'], e['description']])
    output.seek(0)
    return send_file(
        io.BytesIO(output.getvalue().encode()),
        mimetype='text/csv',
        as_attachment=True,
        download_name=f'expenses_{date.today().isoformat()}.csv'
    )

@app.route('/export/excel')
def export_excel():
    user = get_current_user()
    if not user:
        return redirect(url_for('login'))
    conn = get_db()
    expenses = conn.execute(
        'SELECT date, category, amount, payment_method, account, description FROM expenses WHERE user_id=? ORDER BY date DESC',
        (user['user_id'],)
    ).fetchall()
    conn.close()
    df = pd.DataFrame([dict(e) for e in expenses])
    if df.empty:
        df = pd.DataFrame(columns=['date', 'category', 'amount', 'payment_method', 'account', 'description'])
    df.columns = ['Date', 'Category', 'Amount (₹)', 'Payment Method', 'Account', 'Description']
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name='Expenses')
    buf.seek(0)
    return send_file(buf, mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
                     as_attachment=True, download_name=f'expenses_{date.today().isoformat()}.xlsx')

@app.route('/export/pdf')
def export_pdf():
    user = get_current_user()
    if not user:
        return redirect(url_for('login'))
    conn = get_db()
    expenses = conn.execute(
        'SELECT * FROM expenses WHERE user_id=? ORDER BY date DESC LIMIT 100', (user['user_id'],)
    ).fetchall()
    conn.close()
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, topMargin=0.5*inch, bottomMargin=0.5*inch)
    styles = getSampleStyleSheet()
    story = []
    title_style = ParagraphStyle('Title', parent=styles['Title'], fontSize=20, textColor=colors.HexColor('#7C3AED'), spaceAfter=6)
    story.append(Paragraph(f"💰 Expense Report — {user['name']}", title_style))
    story.append(Paragraph(f"Generated on {date.today().strftime('%B %d, %Y')}", styles['Normal']))
    story.append(Spacer(1, 12))
    story.append(HRFlowable(width='100%', thickness=1, color=colors.HexColor('#7C3AED')))
    story.append(Spacer(1, 12))
    table_data = [['Date', 'Category', 'Amount (₹)', 'Payment', 'Description']]
    for e in expenses:
        table_data.append([
            e['date'], e['category'], f"₹{e['amount']:,.0f}",
            e['payment_method'], (e['description'] or '')[:30]
        ])
    table = Table(table_data, colWidths=[1.1*inch, 1.1*inch, 1*inch, 1.1*inch, 2.5*inch])
    table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#7C3AED')),
        ('TEXTCOLOR', (0,0), (-1,0), colors.white),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('FONTSIZE', (0,0), (-1,0), 10),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor('#F3F0FF')]),
        ('FONTSIZE', (0,1), (-1,-1), 8),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#E9D5FF')),
        ('ALIGN', (2,0), (2,-1), 'RIGHT'),
        ('PADDING', (0,0), (-1,-1), 4),
    ]))
    story.append(table)
    doc.build(story)
    buf.seek(0)
    return send_file(buf, mimetype='application/pdf', as_attachment=True,
                     download_name=f'expense_report_{date.today().isoformat()}.pdf')

@app.route("/api/challenges", methods=["POST"])
def api_add_challenge():
    user = get_current_user()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    data = request.get_json()
    conn = get_db()
    conn.execute("INSERT INTO challenges (user_id, title, description, target_amount, start_date, end_date) VALUES (?,?,?,?,?,?)", (user["user_id"], data.get("title",""), data.get("description",""), float(data.get("target_amount",0)), data.get("start_date", date.today().isoformat()), data.get("end_date","")))
    conn.commit()
    conn.close()
    return jsonify({"success": True})

if __name__ == '__main__':
    init_db()
    # Insert demo user if not exists
    conn = get_db()
    demo = conn.execute("SELECT user_id FROM users WHERE email='demo@example.com'").fetchone()
    if not demo:
        conn.execute("INSERT INTO users (name, email, password, monthly_income) VALUES (?,?,?,?)",
                     ('Demo User', 'demo@example.com', hash_password('demo123'), 75000))
        demo_id = conn.execute('SELECT last_insert_rowid()').fetchone()[0]
        for acc in [('Cash', 'Cash', 2000), ('HDFC Bank', 'Bank', 45000), ('HDFC Credit Card', 'Credit Card', 0), ('GPay', 'UPI', 5000)]:
            conn.execute('INSERT INTO accounts (user_id, name, type, balance) VALUES (?,?,?,?)',
                         (demo_id, acc[0], acc[1], acc[2]))
        # Demo expenses
        categories = ['Food', 'Travel', 'Shopping', 'Bills', 'Entertainment', 'Health']
        descriptions = {
            'Food': ['Swiggy order', 'Zomato dinner', 'Grocery - BigBasket', 'Lunch at cafe', 'Coffee & snacks'],
            'Travel': ['Uber - office', 'Petrol fill-up', 'Metro card recharge', 'Ola cab', 'IRCTC ticket'],
            'Shopping': ['Amazon order', 'Flipkart sale', 'Myntra clothes', 'Local market', 'Electronics - Croma'],
            'Bills': ['Electricity bill', 'Jio recharge', 'Internet - ACT', 'Maintenance fee', 'Water bill'],
            'Entertainment': ['Netflix subscription', 'Movie - PVR', 'Spotify premium', 'Gaming', 'BookMyShow'],
            'Health': ['Pharmacy', 'Doctor consultation', 'Gym membership', '1mg medicines', 'Lab tests'],
        }
        amounts = {'Food': (150, 800), 'Travel': (50, 500), 'Shopping': (300, 3000),
                   'Bills': (200, 2000), 'Entertainment': (100, 1000), 'Health': (100, 1500)}
        today2 = date.today()
        for i in range(45):
            d = (today2 - timedelta(days=random.randint(0, 90))).isoformat()
            cat = random.choice(categories)
            amt = round(random.uniform(*amounts[cat]), 0)
            desc = random.choice(descriptions[cat])
            pm = random.choice(['UPI', 'Credit Card', 'Cash', 'Debit Card'])
            conn.execute("INSERT INTO expenses (user_id, category, amount, date, payment_method, description) VALUES (?,?,?,?,?,?)",
                         (demo_id, cat, amt, d, pm, desc))
        # Demo budgets
        month = date.today().strftime('%Y-%m')
        for cat, limit in [('Food', 8000), ('Shopping', 5000), ('Entertainment', 2000), ('Travel', 3000), ('Health', 2000)]:
            conn.execute("INSERT OR IGNORE INTO budgets (user_id, category, limit_amount, month) VALUES (?,?,?,?)",
                         (demo_id, cat, limit, month))
        # Demo investments
        for inv in [('SIP - Mirae Asset', 3000), ('Index Fund - Nifty 50', 5000), ('Fixed Deposit - HDFC', 10000)]:
            conn.execute("INSERT INTO investments (user_id, type, amount, date) VALUES (?,?,?,?)",
                         (demo_id, inv[0], inv[1], (date.today() - timedelta(days=random.randint(1, 30))).isoformat()))
        # Demo recurring
        for r in RECURRING_TEMPLATES[:4]:
            conn.execute("INSERT INTO recurring_expenses (user_id, name, amount, category, payment_method, day_of_month) VALUES (?,?,?,?,?,?)",
                         (demo_id, r['name'], r['amount'], r['category'], r['payment_method'], random.randint(1, 10)))
        conn.commit()
    conn.close()
    print("\n" + "="*60)
    print("  💰 EXPENSE TRACKER — RUNNING!")
    print("="*60)
    print("  🌐 Open: http://localhost:5000")
    print("  👤 Demo login: demo@example.com / demo123")
    print("="*60 + "\n")
    app.run(debug=True, port=5000)