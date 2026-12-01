from flask import Flask, flash, jsonify, redirect, render_template, request, session, url_for
import sqlite3
import json
import os
import secrets

from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__)
# Set SECRET_KEY in the environment for a stable key. Without it, a random key
# is generated on each start (sessions are reset on restart).
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)


def init_db():
    conn = sqlite3.connect("cafe_system.db")
    cursor = conn.cursor()
    
    # جدول المستخدمين
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT DEFAULT 'cashier'
        )
    """)
    
    # جدول الأصناف مع التصنيف وحالة التوفر
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS menu (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            price REAL NOT NULL,
            category TEXT DEFAULT 'مشروبات ساخنة',
            is_available INTEGER DEFAULT 1
        )
    """)
    
    # جدول أزرار الأكثر مبيعاً المخصصة
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS best_sellers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            price REAL NOT NULL
        )
    """)
    
    # جدول طلبات الطاولات المؤقتة والحالات (Open Tabs & Table Status)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS table_orders (
            table_num TEXT PRIMARY KEY,
            order_data TEXT,
            customer_name TEXT,
            discount REAL,
            service REAL,
            table_status TEXT DEFAULT 'متاحة'
        )
    """)
    
    # جدول الفواتير المحفوظة الشاملة
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS invoices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            invoice_num TEXT UNIQUE,
            table_num TEXT,
            customer_name TEXT,
            subtotal REAL,
            discount REAL,
            service REAL,
            total REAL,
            payment_method TEXT DEFAULT 'نقداً',
            print_status TEXT,
            cashier_name TEXT,
            date_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # مستخدم افتراضي
    cursor.execute("SELECT COUNT(*) FROM users")
    if cursor.fetchone()[0] == 0:
        admin_password = os.environ.get("ADMIN_PASSWORD")
        if not admin_password:
            admin_password = secrets.token_urlsafe(9)
            print(f"Created user 'admin' with a random password: {admin_password}")
            print("Set ADMIN_PASSWORD before the first run to choose your own.")
        cursor.execute(
            "INSERT INTO users (username, password, role) VALUES (?, ?, ?)",
            ("admin", generate_password_hash(admin_password), "admin"),
        )

    # أصناف افتراضية عامة مع التصنيفات
    cursor.execute("SELECT COUNT(*) FROM menu")
    if cursor.fetchone()[0] == 0:
        sample_items = [
            ("Coffee VIP", 50.0, "مشروبات ساخنة", 1),
            ("Cappuccino", 70.0, "مشروبات ساخنة", 1),
            ("Espresso", 50.0, "مشروبات ساخنة", 1),
            ("Americano", 70.0, "مشروبات ساخنة", 1),
            ("Turkish Coffee", 50.0, "مشروبات ساخنة", 1),
            ("Black Tea", 20.0, "مشروبات ساخنة", 1),
            ("Fresh Orange Juice", 40.0, "عصائر ومشروبات باردة", 1),
            ("Frech Lemon Mint Juice", 40.0, "عصائر ومشروبات باردة", 1),
            ("Mango Juice", 55.0, "عصائر ومشروبات باردة", 1),
            ("Milkshake", 60.0, "عصائر ومشروبات باردة", 1),
            ("Mineral Water", 20.0, "مياه", 1),
        ]
        cursor.executemany("INSERT INTO menu (name, price, category, is_available) VALUES (?, ?, ?, ?)", sample_items)

    # أزرار أكثر مبيعاً افتراضية
    cursor.execute("SELECT COUNT(*) FROM best_sellers")
    if cursor.fetchone()[0] == 0:
        sample_bs = [
            ("Americano", 70.0),
            ("Espresso", 50.0),
            ("Cappuccino", 70.0),
            ("Coffee VIP", 50.0),
        ]
        cursor.executemany("INSERT INTO best_sellers (name, price) VALUES (?, ?)", sample_bs)

    conn.commit()
    conn.close()


@app.route("/")
def index():
    if "user" not in session:
        return redirect(url_for("login"))

    conn = sqlite3.connect("cafe_system.db")
    cursor = conn.cursor()
    cursor.execute("SELECT id, name, price, category, is_available FROM menu")
    items = cursor.fetchall()

    cursor.execute("SELECT id, name, price FROM best_sellers")
    best_sellers = cursor.fetchall()

    # جلب حالات جميع الطاولات (من 1 إلى 10) لتحديث البطاقات في الواجهة
    cursor.execute("SELECT table_num, table_status, order_data FROM table_orders")
    tables_info = {row[0]: {"status": row[1], "order": row[2]} for row in cursor.fetchall()}

    cursor.execute("SELECT invoice_num FROM invoices ORDER BY id DESC LIMIT 1")
    last_inv = cursor.fetchone()
    next_inv_num = 101
    if last_inv and last_inv[0] and str(last_inv[0]).isdigit():
        next_inv_num = int(last_inv[0]) + 1

    conn.close()

    return render_template("index.html", menu_items=items, best_sellers=best_sellers, next_inv_num=next_inv_num, tables_info=tables_info)


# مسار لوحة التحكم والتقارير (Dashboard)
@app.route("/dashboard")
def dashboard():
    if "user" not in session:
        return redirect(url_for("login"))

    conn = sqlite3.connect("cafe_system.db")
    cursor = conn.cursor()
    
    # إجمالي المبيعات اليومية وعدد الفواتير
    cursor.execute("SELECT SUM(total), COUNT(id) FROM invoices")
    sales_data = cursor.fetchone()
    total_sales = sales_data[0] or 0.0
    total_invoices = sales_data[1] or 0
    
    # متوسط قيمة الفاتورة
    avg_order = (total_sales / total_invoices) if total_invoices > 0 else 0.0
    
    # الطاولات المشغولة حالياً
    cursor.execute("SELECT COUNT(*) FROM table_orders WHERE table_status = 'مشغولة'")
    occupied_tables = cursor.fetchone()[0] or 0
    
    # جلب أحدث 5 فواتير
    cursor.execute("SELECT invoice_num, table_num, customer_name, total, payment_method, date_time FROM invoices ORDER BY id DESC LIMIT 5")
    recent_invoices = cursor.fetchall()
    
    conn.close()

    return render_template("dashboard.html", 
                           total_sales=total_sales, 
                           total_invoices=total_invoices, 
                           avg_order=avg_order, 
                           occupied_tables=occupied_tables, 
                           recent_invoices=recent_invoices)


# مسار جلب طلبات وحالة طاولة معينة
@app.route("/get_table_order/<table_num>")
def get_table_order(table_num):
    if "user" not in session:
        return jsonify({"success": False})
    conn = sqlite3.connect("cafe_system.db")
    cursor = conn.cursor()
    cursor.execute("SELECT order_data, customer_name, discount, service, table_status FROM table_orders WHERE table_num = ?", (table_num,))
    row = cursor.fetchone()
    conn.close()
    if row:
        return jsonify({
            "success": True,
            "order_data": json.loads(row[0]) if row[0] else [],
            "customer_name": row[1] or "",
            "discount": row[2] or 0,
            "service": row[3] or 0,
            "table_status": row[4] or "متاحة"
        })
    return jsonify({"success": True, "order_data": [], "customer_name": "", "discount": 0, "service": 0, "table_status": "متاحة"})


# مسار حفظ وتحديث طلبات وحالة الطاولة مؤقتاً
@app.route("/save_table_order", methods=["POST"])
def save_table_order():
    if "user" not in session:
        return jsonify({"success": False})
    data = request.json
    table_num = data.get("table_num")
    order_data = json.dumps(data.get("order_data", []))
    customer_name = data.get("customer_name", "")
    discount = data.get("discount", 0)
    service = data.get("service", 0)
    
    # تحديد حالة الطاولة تلقائياً بناءً على وجود طلبات أو لا
    items_list = data.get("order_data", [])
    table_status = "مشغولة" if len(items_list) > 0 else "متاحة"
    
    conn = sqlite3.connect("cafe_system.db")
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO table_orders (table_num, order_data, customer_name, discount, service, table_status)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(table_num) DO UPDATE SET
        order_data = excluded.order_data,
        customer_name = excluded.customer_name,
        discount = excluded.discount,
        service = excluded.service,
        table_status = excluded.table_status
    """, (table_num, order_data, customer_name, discount, service, table_status))
    conn.commit()
    conn.close()
    return jsonify({"success": True})


# مسار إضافة صنف جديد للقائمة مع استقبال التصنيف
@app.route("/add_menu_item", methods=["POST"])
def add_menu_item():
    if "user" not in session:
        return jsonify({"success": False})
    name = request.form.get("name")
    price = request.form.get("price")
    category = request.form.get("category", "مشروبات ساخنة")
    if name and price:
        conn = sqlite3.connect("cafe_system.db")
        cursor = conn.cursor()
        cursor.execute("INSERT INTO menu (name, price, category, is_available) VALUES (?, ?, ?, 1)", (name, price, category))
        conn.commit()
        conn.close()
        return jsonify({"success": True})
    return jsonify({"success": False})


# مسار حذف أو أرشفة صنف من القائمة
@app.route("/delete_menu_item/<int:item_id>", methods=["POST"])
def delete_menu_item(item_id):
    if "user" not in session:
        return jsonify({"success": False})
    conn = sqlite3.connect("cafe_system.db")
    cursor = conn.cursor()
    cursor.execute("DELETE FROM menu WHERE id = ?", (item_id,))
    conn.commit()
    conn.close()
    return jsonify({"success": True})


# مسار إضافة زر سريع للأكثر مبيعاً
@app.route("/add_best_seller", methods=["POST"])
def add_best_seller():
    if "user" not in session:
        return jsonify({"success": False})
    name = request.form.get("name")
    price = request.form.get("price")
    if name and price:
        conn = sqlite3.connect("cafe_system.db")
        cursor = conn.cursor()
        cursor.execute("INSERT INTO best_sellers (name, price) VALUES (?, ?)", (name, price))
        conn.commit()
        conn.close()
        return jsonify({"success": True})
    return jsonify({"success": False})


# مسار حذف زر سريع للأكثر مبيعاً
@app.route("/delete_best_seller/<int:bs_id>", methods=["POST"])
def delete_best_seller(bs_id):
    if "user" not in session:
        return jsonify({"success": False})
    conn = sqlite3.connect("cafe_system.db")
    cursor = conn.cursor()
    cursor.execute("DELETE FROM best_sellers WHERE id = ?", (bs_id,))
    conn.commit()
    conn.close()
    return jsonify({"success": True})


# مسار حفظ الفاتورة وطباعتها وتفريغ الطاولة
@app.route("/save_invoice", methods=["POST"])
def save_invoice():
    if "user" not in session:
        return jsonify({"success": False})
    data = request.json
    table_num = data.get("table_num")
    cashier_name = session.get("user", "admin")
    payment_method = data.get("payment_method", "نقداً")
    
    try:
        conn = sqlite3.connect("cafe_system.db")
        cursor = conn.cursor()
        cursor.execute(
            """
                INSERT INTO invoices (invoice_num, table_num, customer_name, subtotal, discount, service, total, payment_method, print_status, cashier_name)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                data.get("invoice_num"),
                table_num,
                data.get("customer_name"),
                data.get("subtotal"),
                data.get("discount"),
                data.get("service"),
                data.get("total"),
                payment_method,
                data.get("print_status"),
                cashier_name,
            ),
        )
        # إعادة الطاولة لحالة "متاحة" وتفريغ الطلبات المؤقتة
        cursor.execute("UPDATE table_orders SET order_data = '[]', customer_name = '', discount = 0, service = 0, table_status = 'متاحة' WHERE table_num = ?", (table_num,))
        conn.commit()
        conn.close()
        return jsonify({"success": True})
    except sqlite3.IntegrityError:
        return jsonify({
            "success": False,
            "error": "رقم الفاتورة مستخدم من قبل! يرجى تغيير رقم الفاتورة.",
        })
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})


# مسار سجل الفواتير السابقة
@app.route("/invoices")
def invoices_page():
    if "user" not in session:
        return redirect(url_for("login"))

    conn = sqlite3.connect("cafe_system.db")
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id, invoice_num, table_num, customer_name, subtotal, discount, service, total, payment_method, print_status, cashier_name, date_time FROM invoices ORDER BY id DESC"
    )
    invoices_list = cursor.fetchall()
    conn.close()

    return render_template("invoices.html", invoices=invoices_list)


# مسار حذف فاتورة من السجل
@app.route("/delete_invoice/<int:inv_id>", methods=["POST"])
def delete_invoice(inv_id):
    if "user" not in session:
        return jsonify({"success": False})
    try:
        conn = sqlite3.connect("cafe_system.db")
        cursor = conn.cursor()
        cursor.execute("DELETE FROM invoices WHERE id = ?", (inv_id,))
        conn.commit()
        conn.close()
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"success": False})


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        conn = sqlite3.connect("cafe_system.db")
        cursor = conn.cursor()
        cursor.execute("SELECT id, password FROM users WHERE username = ?", (username,))
        user = cursor.fetchone()
        valid = False
        if user:
            stored = user[1]
            if stored.startswith(("pbkdf2:", "scrypt:")):
                valid = check_password_hash(stored, password)
            elif stored == password:
                # Legacy plain-text password: accept once and store a hash.
                valid = True
                cursor.execute(
                    "UPDATE users SET password = ? WHERE id = ?",
                    (generate_password_hash(password), user[0]),
                )
                conn.commit()
        conn.close()

        if valid:
            session["user"] = username
            return redirect(url_for("index"))
        else:
            flash("اسم المستخدم أو كلمة المرور غير صحيحة!", "danger")

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.pop("user", None)
    return redirect(url_for("login"))


if __name__ == "__main__":
    init_db()
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1", port=5000)
