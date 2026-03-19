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

# ================== SEED DATA ==================
def seed_data():
    if Perfume.query.first():
        return  # ถ้ามีแล้ว ไม่ต้องเพิ่มซ้ำ

    perfumes = [
        Perfume(name="Dior Sauvage", brand="Dior", price=4590, stock=12,
                image_url="https://images.unsplash.com/photo-1594035910387-fea47794261f?auto=format&fit=crop&w=800&q=80",
                promo_text="ลด 10%", description="กลิ่นสดชื่นหรูหรา"),

        Perfume(name="Bleu de Chanel", brand="Chanel", price=5250, stock=8,
                image_url="https://images.unsplash.com/photo-1541643600914-78b084683601?auto=format&fit=crop&w=800&q=80",
                promo_text="ส่งฟรี", description="กลิ่นสะอาด ดูแพง"),

        Perfume(name="Acqua di Gio", brand="Armani", price=3990, stock=10,
                image_url="https://images.unsplash.com/photo-1615634260167-c8cdede054de?auto=format&fit=crop&w=800&q=80",
                promo_text="ซื้อ 2 ลด 5%", description="กลิ่นทะเล สดชื่น"),

        Perfume(name="Versace Eros", brand="Versace", price=3890, stock=7,
                image_url="https://image-optimizer-th.production.sephora-asia.net/images/product_images/zoom_8011003809219-Versace-Eros-EDT-100ml---1_041f080c530358bdb048bc41536596840833837e_1619267288.png",
                promo_text="แถมถุง", description="กลิ่นหวานเซ็กซี่"),

        Perfume(name="Y EDP", brand="YSL", price=4690, stock=9,
                image_url="https://images.unsplash.com/photo-1523293182086-7651a899d37f?auto=format&fit=crop&w=800&q=80",
                promo_text="ลด 300 บาท", description="กลิ่นโมเดิร์น"),

        Perfume(name="CK One", brand="Calvin Klein", price=2290, stock=15,
                image_url="https://www.central.co.th/_next/image?url=https%3A%2F%2Fassets.central.co.th%2Ffile-assets%2FCDSPIM%2Fweb%2FImage%2FCDS1454%2Fcalvinklein-ckoneeaudetoilette100ml-CDS14546587-1.webp&w=1920&q=75",
                promo_text="ราคาพิเศษ", description="กลิ่นยูนิเซ็กซ์"),

        Perfume(name="Miss Dior", brand="Dior", price=4190, stock=6,
                image_url="https://images.unsplash.com/photo-1616949755610-8c9bbc08f138?auto=format&fit=crop&w=800&q=80",
                promo_text="ของแท้", description="กลิ่นดอกไม้"),

        Perfume(name="Coco Mademoiselle", brand="Chanel", price=5590, stock=5,
                image_url="https://images.unsplash.com/photo-1622618991746-fe6004db3a47?auto=format&fit=crop&w=800&q=80",
                promo_text="แถมมินิ", description="กลิ่นหรูผู้หญิง"),

        Perfume(name="La Vie Est Belle", brand="Lancome", price=4490, stock=8,
                image_url="https://www.cartier.com/dw/image/v2/BGTJ_PRD/on/demandware.static/-/Sites-cartier-master/default/dw17629dc8/images/large/efbc6493e63d573a8e2bf4df44672f49.png?sw=2000&sh=2000&sm=fit&sfrm=png",
                promo_text="ลด 12%", description="หวานอบอุ่น"),

        Perfume(name="Gucci Bloom", brand="Gucci", price=4290, stock=7,
                image_url="https://img.kingpowerclick.com/cdn-cgi/image/format=auto/kingpower-com/image/upload/w_640/v1654137405/prod/959007-L2.jpg",
                promo_text="ลดเพิ่ม", description="กลิ่นดอกไม้"),

        Perfume(name="Jo Malone Pear", brand="Jo Malone", price=5290, stock=6,
                image_url="https://images.unsplash.com/photo-1618331835717-801e976710b2?auto=format&fit=crop&w=800&q=80",
                promo_text="ห่อของขวัญ", description="กลิ่นสะอาด"),

        Perfume(name="Burberry Her", brand="Burberry", price=3990, stock=9,
                image_url="https://images.unsplash.com/photo-1621939514649-280e2ee25f60?auto=format&fit=crop&w=800&q=80",
                promo_text="โปรเปิดร้าน", description="ผลไม้หวาน"),

        Perfume(name="Daisy", brand="Marc Jacobs", price=3590, stock=11,
                image_url="https://encrypted-tbn0.gstatic.com/shopping?q=tbn:ANd9GcQzIrfGBUa_ipqVTZ7x2eL5AqAYCDEWSB379QB8rPSiXap2rygy9jjdXbTSkHV44jbxhVdxPQ2911A8qDsUDk3LYsFCBLhfxW-t3VZ5Ra8syNewvnFTjhpGiGRE6geJ_lTSjuig9Q&usqp=CAc",
                promo_text="ส่งฟรี", description="น่ารักสดใส"),

        Perfume(name="Montblanc Legend", brand="Montblanc", price=2790, stock=13,
                image_url="https://images.unsplash.com/photo-1608528577891-eb055944f2e7?auto=format&fit=crop&w=800&q=80",
                promo_text="ลดพิเศษ", description="สุภาพหรู"),

        Perfume(name="Bvlgari Omnia", brand="Bvlgari", price=3790, stock=7,
                image_url="https://images.unsplash.com/photo-1617897903246-719242758050?auto=format&fit=crop&w=800&q=80",
                promo_text="แถมกล่อง", description="หอมสะอาด")
    ]

    db.session.add_all(perfumes)
    db.session.commit()


# ================== RUN APP (สำคัญมาก) ==================
with app.app_context():
    db.create_all()
    seed_data()