"""Customer, authentication, ordering and restaurant admin routes."""
from datetime import date, timedelta
from functools import wraps
import re

from flask import Blueprint, jsonify, render_template, request, session, redirect, url_for
from werkzeug.security import check_password_hash, generate_password_hash
import mysql.connector

from backend import models

pages = Blueprint("pages", __name__)
api = Blueprint("food_api", __name__, url_prefix="/api")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
STATUSES = {"Pending", "Preparing", "Out for Delivery", "Delivered", "Cancelled"}


def clean(value):
    if isinstance(value, list):
        return [clean(v) for v in value]
    if isinstance(value, dict):
        return {k: clean(v) for k, v in value.items()}
    if hasattr(value, "isoformat"):
        return value.isoformat()
    if isinstance(value, bytes):
        return value.decode("utf-8", "replace")
    return value


def current_user():
    if "user_id" not in session:
        return None
    user = models.query("SELECT id,name,email,role,phone,is_active FROM users WHERE id=%s", (session["user_id"],), one=True)
    if not user or not user["is_active"]:
        session.clear()
        return None
    return user


def signed_in(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        if not current_user():
            return jsonify({"error": "Please sign in to continue"}), 401
        return fn(*args, **kwargs)
    return wrapped


def admin_only(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        user = current_user()
        if not user:
            return jsonify({"error": "Please sign in to continue"}), 401
        if user["role"] != "admin":
            return jsonify({"error": "Admin access required"}), 403
        return fn(*args, **kwargs)
    return wrapped


@pages.get("/")
def home():
    return render_template("index.html")


@pages.get("/login")
def login_page():
    return render_template("login.html")


@pages.get("/register")
def register_page():
    return render_template("register.html")


@pages.get("/admin")
def admin_page():
    user = current_user()
    if not user:
        return redirect(url_for("pages.login_page", next="/admin"))
    if user["role"] != "admin":
        return redirect(url_for("pages.home"))
    return render_template("admin.html")


@api.post("/auth/register")
def register():
    data = request.get_json(silent=True) or {}
    name, email, password = (data.get("name") or "").strip(), (data.get("email") or "").strip().lower(), data.get("password") or ""
    if len(name) < 2:
        return jsonify({"error": "Please enter your full name."}), 400
    if not EMAIL_RE.match(email):
        return jsonify({"error": "Please enter a valid email address."}), 400
    if len(password) < 8:
        return jsonify({"error": "Password must be at least 8 characters."}), 400
    try:
        # The first account is the restaurant admin; subsequent accounts are customers.
        role = "admin" if models.query("SELECT id FROM users WHERE role='admin' LIMIT 1", one=True) is None else "customer"
        uid = models.execute("INSERT INTO users (name,email,password_hash,role) VALUES (%s,%s,%s,%s)",
                             (name[:100], email, generate_password_hash(password), role))
    except mysql.connector.IntegrityError:
        return jsonify({"error": "An account with this email already exists."}), 409
    session.clear()
    session["user_id"] = uid
    return jsonify({"message": "Welcome to Saffron & Sage!", "user": clean(current_user()), "redirect": "/admin" if role == "admin" else "/"}), 201


@api.post("/auth/login")
def login():
    data = request.get_json(silent=True) or {}
    email, password = (data.get("email") or "").strip().lower(), data.get("password") or ""
    user = models.query("SELECT id,name,email,password_hash,role,phone,is_active FROM users WHERE email=%s", (email,), one=True)
    if not user or not user["is_active"] or not check_password_hash(user["password_hash"], password):
        return jsonify({"error": "That email and password don’t match."}), 401
    session.clear()
    session["user_id"] = user["id"]
    user.pop("password_hash", None)
    return jsonify({"message": "You’re signed in.", "user": clean(user), "redirect": "/admin" if user["role"] == "admin" else (request.args.get("next") or "/")})


@api.post("/auth/logout")
def logout():
    session.clear()
    return jsonify({"message": "Signed out"})


@api.get("/me")
def me():
    return jsonify(clean(current_user()))


@api.get("/categories")
def categories():
    rows = models.query("SELECT c.id,c.name,c.slug,c.icon,c.description,COUNT(f.id) AS item_count FROM categories c LEFT JOIN food_items f ON f.category_id=c.id AND f.is_available=1 WHERE c.is_active=1 GROUP BY c.id ORDER BY c.sort_order,c.name")
    return jsonify(clean(rows))


@api.get("/foods")
def foods():
    include_unavailable = current_user() and current_user()["role"] == "admin" and request.args.get("all") == "1"
    where = "" if include_unavailable else "WHERE f.is_available=1"
    rows = models.query("SELECT f.id,f.name,f.description,f.price,f.image_url,f.rating,f.review_count,f.is_available,f.category_id,c.name AS category,c.slug AS category_slug FROM food_items f JOIN categories c ON c.id=f.category_id " + where + " ORDER BY f.is_featured DESC,f.id")
    return jsonify(clean(rows))


def food_payload(data):
    name = (data.get("name") or "").strip()
    description = (data.get("description") or "").strip()
    try:
        price = float(data.get("price"))
        category_id = int(data.get("category_id"))
    except (TypeError, ValueError):
        raise ValueError("Choose a category and enter a valid price.")
    if len(name) < 2 or price <= 0:
        raise ValueError("Enter a dish name and a price greater than zero.")
    image_url = (data.get("image_url") or "").strip()
    if not image_url.startswith(("https://", "http://")):
        raise ValueError("Add a valid image URL for this dish.")
    if not models.query("SELECT id FROM categories WHERE id=%s AND is_active=1", (category_id,), one=True):
        raise ValueError("Choose a valid category.")
    return (name[:140], description[:500], round(price, 2), image_url[:500], category_id,
            int(bool(data.get("is_available", True))), int(bool(data.get("is_featured", False))))


@api.post("/foods")
@admin_only
def add_food():
    try:
        values = food_payload(request.get_json(silent=True) or {})
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    fid = models.execute("INSERT INTO food_items (name,description,price,image_url,category_id,is_available,is_featured) VALUES (%s,%s,%s,%s,%s,%s,%s)", values)
    return jsonify({"id": fid, "message": "Dish added"}), 201


@api.put("/foods/<int:fid>")
@admin_only
def edit_food(fid):
    try:
        values = food_payload(request.get_json(silent=True) or {})
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    if not models.query("SELECT id FROM food_items WHERE id=%s", (fid,), one=True):
        return jsonify({"error": "Dish not found."}), 404
    models.execute("UPDATE food_items SET name=%s,description=%s,price=%s,image_url=%s,category_id=%s,is_available=%s,is_featured=%s WHERE id=%s", values + (fid,))
    return jsonify({"message": "Dish updated"})


@api.delete("/foods/<int:fid>")
@admin_only
def delete_food(fid):
    # Archive rather than erase dishes that may be referenced by historical orders.
    if not models.query("SELECT id FROM food_items WHERE id=%s", (fid,), one=True):
        return jsonify({"error": "Dish not found."}), 404
    models.execute("UPDATE food_items SET is_available=0 WHERE id=%s", (fid,))
    return jsonify({"message": "Dish removed from the menu"})


@api.get("/orders")
@signed_in
def my_orders():
    rows = models.query("SELECT o.id,o.status,o.total,o.delivery_name,o.delivery_address,o.created_at,COUNT(oi.id) AS item_count FROM orders o LEFT JOIN order_items oi ON oi.order_id=o.id WHERE o.user_id=%s GROUP BY o.id ORDER BY o.created_at DESC", (session["user_id"],))
    for row in rows:
        row["items"] = models.query("SELECT oi.food_item_id,oi.quantity,oi.unit_price,f.name FROM order_items oi JOIN food_items f ON f.id=oi.food_item_id WHERE oi.order_id=%s", (row["id"],))
    return jsonify(clean(rows))


@api.post("/orders")
@signed_in
def place_order():
    data = request.get_json(silent=True) or {}
    name, phone, address = (data.get("name") or "").strip(), (data.get("phone") or "").strip(), (data.get("address") or "").strip()
    raw_items = data.get("items") or []
    if len(name) < 2 or len(phone) < 7 or len(address) < 8:
        return jsonify({"error": "Add your name, a valid phone number, and full delivery address."}), 400
    merged = {}
    try:
        for item in raw_items:
            fid, qty = int(item.get("id")), int(item.get("quantity"))
            if qty < 1 or qty > 25:
                raise ValueError
            merged[fid] = min(25, merged.get(fid, 0) + qty)
    except (TypeError, ValueError, AttributeError):
        return jsonify({"error": "Your cart contains an invalid item."}), 400
    if not merged:
        return jsonify({"error": "Your cart is empty."}), 400
    payment_method = (data.get("payment_method") or "Cash on delivery").strip()
    if payment_method not in {"Cash on delivery", "Card on delivery"}:
        return jsonify({"error": "Choose a supported payment method."}), 400
    db, cur = models.get_db(), models.get_db().cursor(dictionary=True)
    try:
        lines, total = [], 0.0
        for fid, qty in merged.items():
            cur.execute("SELECT id,name,price,is_available FROM food_items WHERE id=%s FOR UPDATE", (fid,))
            food = cur.fetchone()
            if not food or not food["is_available"]:
                raise ValueError("One of those dishes is no longer available. Refresh your menu and try again.")
            total += float(food["price"]) * qty
            lines.append((fid, qty, food["price"]))
        total = round(total + (3.50 if total < 35 else 0), 2)
        cur.execute("INSERT INTO orders (user_id,status,total,delivery_name,delivery_phone,delivery_address) VALUES (%s,'Pending',%s,%s,%s,%s)",
                    (session["user_id"], total, name[:100], phone[:30], address[:500]))
        order_id = cur.lastrowid
        for fid, qty, price in lines:
            cur.execute("INSERT INTO order_items (order_id,food_item_id,quantity,unit_price) VALUES (%s,%s,%s,%s)", (order_id, fid, qty, price))
        cur.execute("INSERT INTO payments (order_id,amount,method,status) VALUES (%s,%s,%s,'Pending')", (order_id, total, payment_method))
        cur.execute("UPDATE users SET phone=%s WHERE id=%s AND (phone IS NULL OR phone='')", (phone[:30], session["user_id"]))
        db.commit()
    except ValueError as exc:
        db.rollback()
        return jsonify({"error": str(exc)}), 400
    except Exception:
        db.rollback()
        raise
    finally:
        cur.close()
    return jsonify({"message": "Your order is confirmed!", "order_id": order_id, "total": total}), 201


@api.post("/foods/<int:fid>/reviews")
@signed_in
def review_food(fid):
    data = request.get_json(silent=True) or {}
    try:
        rating = int(data.get("rating"))
    except (TypeError, ValueError):
        rating = 0
    comment = (data.get("comment") or "").strip()
    if rating < 1 or rating > 5:
        return jsonify({"error": "Choose a rating from 1 to 5."}), 400
    if not models.query("SELECT o.id FROM orders o JOIN order_items oi ON oi.order_id=o.id WHERE o.user_id=%s AND oi.food_item_id=%s AND o.status='Delivered' LIMIT 1", (session["user_id"], fid), one=True):
        return jsonify({"error": "You can review a dish after it has been delivered."}), 400
    try:
        models.execute("INSERT INTO reviews (user_id,food_item_id,rating,comment) VALUES (%s,%s,%s,%s)", (session["user_id"], fid, rating, comment[:500] or None))
    except mysql.connector.IntegrityError:
        return jsonify({"error": "You have already reviewed this dish."}), 409
    models.execute("UPDATE food_items SET rating=(SELECT ROUND(AVG(rating),1) FROM reviews WHERE food_item_id=%s),review_count=(SELECT COUNT(*) FROM reviews WHERE food_item_id=%s) WHERE id=%s", (fid, fid, fid))
    return jsonify({"message": "Thanks for sharing your review!"}), 201


@api.get("/admin/summary")
@admin_only
def summary():
    stats = models.query("SELECT (SELECT COUNT(*) FROM orders) AS total_orders,(SELECT COALESCE(SUM(total),0) FROM orders WHERE status<>'Cancelled') AS revenue,(SELECT COUNT(*) FROM users WHERE role='customer') AS customers,(SELECT COUNT(*) FROM food_items WHERE is_available=1) AS available_items,(SELECT COUNT(*) FROM orders WHERE status IN ('Pending','Preparing','Out for Delivery')) AS active_orders", one=True)
    recent = models.query("SELECT o.id,o.status,o.total,o.created_at,u.name AS customer FROM orders o JOIN users u ON u.id=o.user_id ORDER BY o.created_at DESC LIMIT 7")
    popular = models.query("SELECT f.id,f.name,f.image_url,COALESCE(SUM(oi.quantity),0) AS quantity FROM food_items f LEFT JOIN order_items oi ON oi.food_item_id=f.id GROUP BY f.id ORDER BY quantity DESC LIMIT 5")
    return jsonify({"stats": clean(stats), "recent": clean(recent), "popular": clean(popular)})


@api.get("/admin/orders")
@admin_only
def admin_orders():
    rows = models.query("SELECT o.id,o.status,o.total,o.delivery_name,o.delivery_phone,o.delivery_address,o.created_at,u.email,COUNT(oi.id) AS item_count,GROUP_CONCAT(CONCAT(f.name,' × ',oi.quantity) ORDER BY f.name SEPARATOR ', ') AS items FROM orders o JOIN users u ON u.id=o.user_id LEFT JOIN order_items oi ON oi.order_id=o.id LEFT JOIN food_items f ON f.id=oi.food_item_id GROUP BY o.id ORDER BY o.created_at DESC")
    return jsonify(clean(rows))


@api.put("/admin/orders/<int:oid>")
@admin_only
def set_order_status(oid):
    status = (request.get_json(silent=True) or {}).get("status")
    if status not in STATUSES:
        return jsonify({"error": "Choose a valid order status."}), 400
    if not models.query("SELECT id FROM orders WHERE id=%s", (oid,), one=True):
        return jsonify({"error": "Order not found."}), 404
    models.execute("UPDATE orders SET status=%s WHERE id=%s", (status, oid))
    if status in {"Delivered", "Cancelled"}:
        models.execute("UPDATE payments SET status=%s WHERE order_id=%s", ("Paid" if status == "Delivered" else "Cancelled", oid))
    return jsonify({"message": "Order status updated"})


@api.get("/admin/customers")
@admin_only
def customers():
    rows = models.query("SELECT u.id,u.name,u.email,u.phone,u.is_active,u.created_at,COUNT(o.id) AS order_count,COALESCE(SUM(CASE WHEN o.status<>'Cancelled' THEN o.total ELSE 0 END),0) AS lifetime_value FROM users u LEFT JOIN orders o ON o.user_id=u.id WHERE u.role='customer' GROUP BY u.id ORDER BY u.created_at DESC")
    return jsonify(clean(rows))


@api.put("/admin/customers/<int:uid>")
@admin_only
def update_customer(uid):
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    email = (data.get("email") or "").strip().lower()
    phone = (data.get("phone") or "").strip()
    if len(name) < 2 or not EMAIL_RE.match(email):
        return jsonify({"error": "Enter a name and a valid email address."}), 400
    try:
        models.execute("UPDATE users SET name=%s,email=%s,phone=%s WHERE id=%s AND role='customer'", (name[:100], email[:150], phone[:30] or None, uid))
    except mysql.connector.IntegrityError:
        return jsonify({"error": "That email address is already in use."}), 409
    if not models.query("SELECT id FROM users WHERE id=%s AND role='customer'", (uid,), one=True):
        return jsonify({"error": "Customer not found."}), 404
    return jsonify({"message": "Customer information updated"})


@api.put("/admin/customers/<int:uid>/active")
@admin_only
def set_customer_active(uid):
    data = request.get_json(silent=True) or {}
    if not isinstance(data.get("active"), bool):
        return jsonify({"error": "Choose whether the account should be active."}), 400
    active = bool(data.get("active"))
    changed = models.execute("UPDATE users SET is_active=%s WHERE id=%s AND role='customer'", (active, uid))
    if not models.query("SELECT id FROM users WHERE id=%s AND role='customer'", (uid,), one=True):
        return jsonify({"error": "Customer not found."}), 404
    return jsonify({"message": "Customer account restored" if active else "Customer account suspended"})


@api.get("/admin/reports")
@admin_only
def reports():
    try:
        days = min(max(int(request.args.get("days", 7)), 7), 90)
    except ValueError:
        days = 7
    start = date.today() - timedelta(days=days - 1)
    daily = models.query("SELECT DATE(created_at) AS day,COUNT(*) AS orders,COALESCE(SUM(total),0) AS revenue FROM orders WHERE status<>'Cancelled' AND created_at >= %s GROUP BY DATE(created_at) ORDER BY day", (start,))
    top = models.query("SELECT f.name,SUM(oi.quantity) AS quantity,ROUND(SUM(oi.quantity*oi.unit_price),2) AS revenue FROM order_items oi JOIN food_items f ON f.id=oi.food_item_id JOIN orders o ON o.id=oi.order_id WHERE o.status<>'Cancelled' AND o.created_at >= %s GROUP BY f.id ORDER BY quantity DESC LIMIT 8", (start,))
    return jsonify({"daily": clean(daily), "top": clean(top)})


@api.route("/admin/categories", methods=["GET", "POST"])
@admin_only
def manage_categories():
    if request.method == "GET":
        return jsonify(clean(models.query("SELECT id,name,slug,icon,description,is_active FROM categories ORDER BY sort_order,name")))
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    if len(name) < 2:
        return jsonify({"error": "Category name must be at least 2 characters."}), 400
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    try:
        cid = models.execute("INSERT INTO categories (name,slug,icon,description) VALUES (%s,%s,%s,%s)", (name[:80], slug[:90], (data.get("icon") or "🍽️")[:12], (data.get("description") or "")[:255]))
    except mysql.connector.IntegrityError:
        return jsonify({"error": "That category already exists."}), 409
    return jsonify({"id": cid, "message": "Category added"}), 201


@api.delete("/admin/categories/<int:cid>")
@admin_only
def delete_category(cid):
    if models.query("SELECT id FROM food_items WHERE category_id=%s AND is_available=1 LIMIT 1", (cid,), one=True):
        return jsonify({"error": "Move or archive this category’s dishes first."}), 409
    models.execute("UPDATE categories SET is_active=0 WHERE id=%s", (cid,))
    return jsonify({"message": "Category archived"})
