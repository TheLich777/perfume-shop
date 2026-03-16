import os
from flask import Flask, render_template, request, redirect, url_for, flash
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from models import db, User, Perfume, Order
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "mysecretkey")
app.config["SQLALCHEMY_DATABASE_URI"] = os.getenv("DATABASE_URL", "sqlite:///test.db")
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db.init_app(app)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

@app.route("/")
def index():
    perfumes = Perfume.query.all()
    hero_perfumes = Perfume.query.limit(5).all()
    return render_template("index.html", perfumes=perfumes, hero_perfumes=hero_perfumes)

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form["username"]
        email = request.form["email"]
        password = generate_password_hash(request.form["password"])

        old_user = User.query.filter(
            (User.username == username) | (User.email == email)
        ).first()

        if old_user:
            flash("ชื่อผู้ใช้หรืออีเมลนี้ถูกใช้แล้ว")
            return redirect(url_for("register"))

        user = User(username=username, email=email, password=password)
        db.session.add(user)
        db.session.commit()
        flash("สมัครสมาชิกสำเร็จ")
        return redirect(url_for("login"))
    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"]
        password = request.form["password"]

        user = User.query.filter_by(email=email).first()
        if user and check_password_hash(user.password, password):
            login_user(user)
            flash("เข้าสู่ระบบสำเร็จ")
            return redirect(url_for("index"))

        flash("อีเมลหรือรหัสผ่านไม่ถูกต้อง")
    return render_template("login.html")

@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("ออกจากระบบแล้ว")
    return redirect(url_for("login"))

@app.route("/perfumes")
def perfumes():
    keyword = request.args.get("keyword", "")
    if keyword:
        perfumes = Perfume.query.filter(
            Perfume.name.ilike(f"%{keyword}%") |
            Perfume.brand.ilike(f"%{keyword}%")
        ).all()
    else:
        perfumes = Perfume.query.all()

    return render_template("perfumes.html", perfumes=perfumes)

@app.route("/perfumes/add", methods=["GET", "POST"])
@login_required
def add_perfume():
    if request.method == "POST":
        perfume = Perfume(
            name=request.form["name"],
            brand=request.form["brand"],
            price=float(request.form["price"]),
            stock=int(request.form["stock"]),
            description=request.form["description"],
            image_url=request.form["image_url"],
            promo_text=request.form["promo_text"]
        )
        db.session.add(perfume)
        db.session.commit()
        flash("เพิ่มสินค้าสำเร็จ")
        return redirect(url_for("perfumes"))

    return render_template("add_perfume.html")

@app.route("/perfumes/edit/<int:id>", methods=["GET", "POST"])
@login_required
def edit_perfume(id):
    perfume = Perfume.query.get_or_404(id)

    if request.method == "POST":
        perfume.name = request.form["name"]
        perfume.brand = request.form["brand"]
        perfume.price = float(request.form["price"])
        perfume.stock = int(request.form["stock"])
        perfume.description = request.form["description"]
        perfume.image_url = request.form["image_url"]
        perfume.promo_text = request.form["promo_text"]

        db.session.commit()
        flash("แก้ไขสินค้าสำเร็จ")
        return redirect(url_for("perfumes"))

    return render_template("edit_perfume.html", perfume=perfume)

@app.route("/perfumes/delete/<int:id>")
@login_required
def delete_perfume(id):
    perfume = Perfume.query.get_or_404(id)
    db.session.delete(perfume)
    db.session.commit()
    flash("ลบสินค้าสำเร็จ")
    return redirect(url_for("perfumes"))

@app.route("/checkout/<int:perfume_id>", methods=["GET", "POST"])
@login_required
def checkout(perfume_id):
    perfume = Perfume.query.get_or_404(perfume_id)

    if request.method == "POST":
        quantity = int(request.form["quantity"])
        payment_method = request.form["payment_method"]

        if quantity <= 0:
            flash("จำนวนสินค้าต้องมากกว่า 0")
            return redirect(url_for("checkout", perfume_id=perfume.id))

        if perfume.stock < quantity:
            flash("สินค้าในสต็อกไม่เพียงพอ")
            return redirect(url_for("checkout", perfume_id=perfume.id))

        total_price = perfume.price * quantity

        order = Order(
            user_id=current_user.id,
            perfume_id=perfume.id,
            quantity=quantity,
            total_price=total_price,
            payment_method=payment_method
        )

        perfume.stock -= quantity
        db.session.add(order)
        db.session.commit()

        flash("สั่งซื้อสำเร็จ")
        return redirect(url_for("receipt", order_id=order.id))

    return render_template("checkout.html", perfume=perfume)

@app.route("/orders")
@login_required
def orders():
    orders = Order.query.filter_by(user_id=current_user.id).order_by(Order.id.desc()).all()
    return render_template("orders.html", orders=orders)

@app.route("/receipt/<int:order_id>")
@login_required
def receipt(order_id):
    order = Order.query.get_or_404(order_id)

    if order.user_id != current_user.id:
        flash("คุณไม่มีสิทธิ์ดูใบเสร็จนี้")
        return redirect(url_for("orders"))

    return render_template("receipt.html", order=order)

with app.app_context():
    db.create_all()