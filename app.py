import os
import smtplib
from email.mime.text import MIMEText
from functools import wraps
from datetime import datetime, date

from flask import Flask, render_template, request, redirect, url_for, flash
from flask_login import (
    LoginManager, login_user, logout_user, login_required, current_user
)

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from models import (
    db, User, Employee, Payroll, PayrollLine, InventoryItem,
    Supplier, PurchaseOrder, PurchaseOrderLine, Voucher, Patient, SatisfactionSurvey
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# 배포 환경(Render 등)에서는 DATABASE_URL 환경변수로 Postgres(예: Neon)를 사용하고,
# 로컬에서 그냥 python app.py로 실행할 때는 기존처럼 로컬 SQLite 파일을 사용합니다.
database_url = os.environ.get("DATABASE_URL")
if database_url:
    # Render/Neon이 주는 URL은 postgres:// 로 시작하는데 SQLAlchemy는 postgresql:// 을 요구합니다.
    if database_url.startswith("postgres://"):
        database_url = database_url.replace("postgres://", "postgresql://", 1)
else:
    database_url = "sqlite:///" + os.path.join(BASE_DIR, "dental_ecount.db")

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dental-ecount-dev-secret")
app.config["SQLALCHEMY_DATABASE_URI"] = database_url
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db.init_app(app)

login_manager = LoginManager(app)
login_manager.login_view = "login"
login_manager.login_message = "로그인이 필요합니다."


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


def admin_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin:
            flash("관리자만 접근할 수 있는 페이지입니다.", "danger")
            return redirect(url_for("dashboard"))
        return f(*args, **kwargs)
    return wrapper


def parse_date(s):
    if not s:
        return None
    return datetime.strptime(s, "%Y-%m-%d").date()


# ---------------- 이메일 발송 ----------------
def send_payslip_email(payroll):
    """SMTP 설정(.env)이 되어있어야 실제 발송됩니다. 설정이 없으면 예외 메시지를 반환합니다."""
    smtp_host = os.environ.get("SMTP_HOST")
    smtp_port = os.environ.get("SMTP_PORT", "587")
    smtp_user = os.environ.get("SMTP_USER")
    smtp_password = os.environ.get("SMTP_PASSWORD")
    from_name = os.environ.get("SMTP_FROM_NAME", "스탠다드치과")

    if not (smtp_host and smtp_user and smtp_password):
        return False, "이메일(SMTP) 설정이 되어있지 않습니다. .env 파일을 확인해주세요."

    employee = payroll.employee
    if not employee.email:
        return False, f"{employee.name}님의 이메일 주소가 등록되어 있지 않습니다."

    lines_text = "\n".join(
        f"  - {l.name} ({l.category}): {l.amount:,}원" for l in payroll.lines
    )
    body = f"""{employee.name}님, {payroll.year_month} 급여명세서입니다.

[지급/공제 내역]
{lines_text}

총지급액: {payroll.gross_pay:,}원
공제총액: {payroll.deduction_total:,}원
실지급액: {payroll.net_pay:,}원

{('메모: ' + payroll.memo) if payroll.memo else ''}
"""
    msg = MIMEText(body)
    msg["Subject"] = f"[{from_name}] {payroll.year_month} 급여명세서"
    msg["From"] = smtp_user
    msg["To"] = employee.email

    try:
        with smtplib.SMTP(smtp_host, int(smtp_port)) as server:
            server.starttls()
            server.login(smtp_user, smtp_password)
            server.sendmail(smtp_user, [employee.email], msg.as_string())
        return True, "발송 완료"
    except Exception as e:
        return False, f"발송 실패: {e}"


# ---------------- 인증 ----------------
@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = User.query.filter_by(username=username).first()
        if user and user.check_password(password):
            login_user(user)
            return redirect(url_for("dashboard"))
        flash("아이디 또는 비밀번호가 올바르지 않습니다.", "danger")
    return render_template("login.html")


@app.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("login"))


# ---------------- 대시보드 ----------------
@app.route("/")
@login_required
def dashboard():
    low_stock = InventoryItem.query.filter(
        InventoryItem.current_stock <= InventoryItem.safety_stock
    ).all()
    pending_orders = PurchaseOrder.query.filter_by(status="발주").count()
    this_month = date.today().strftime("%Y-%m")

    payroll_sum = 0
    if current_user.is_admin:
        payrolls_this_month = Payroll.query.filter_by(year_month=this_month).all()
        payroll_sum = sum(p.net_pay for p in payrolls_this_month)

    # DB 종류(SQLite/Postgres)에 상관없이 동작하도록 strftime 대신 날짜 범위로 필터링
    import calendar
    _year, _mon = map(int, this_month.split("-"))
    _month_start = date(_year, _mon, 1)
    _month_end = date(_year, _mon, calendar.monthrange(_year, _mon)[1])
    voucher_sum = db.session.query(db.func.sum(Voucher.amount)).filter(
        Voucher.date >= _month_start, Voucher.date <= _month_end
    ).scalar() or 0
    survey_avg = db.session.query(db.func.avg(SatisfactionSurvey.score)).scalar()
    survey_avg = round(survey_avg, 1) if survey_avg else None
    survey_count = SatisfactionSurvey.query.count()
    employee_count = Employee.query.filter_by(status="재직").count()
    patient_count = Patient.query.count()
    recent_surveys = SatisfactionSurvey.query.order_by(SatisfactionSurvey.visit_date.desc()).limit(5).all()

    return render_template(
        "dashboard.html",
        low_stock=low_stock,
        pending_orders=pending_orders,
        payroll_sum=payroll_sum,
        voucher_sum=voucher_sum,
        survey_avg=survey_avg,
        survey_count=survey_count,
        employee_count=employee_count,
        patient_count=patient_count,
        recent_surveys=recent_surveys,
        this_month=this_month,
    )


# ---------------- 구매관리 ----------------
@app.route("/purchase/suppliers")
@login_required
def supplier_list():
    suppliers = Supplier.query.order_by(Supplier.id.desc()).all()
    return render_template("purchase/suppliers.html", suppliers=suppliers)


@app.route("/purchase/suppliers/new", methods=["GET", "POST"])
@login_required
def supplier_new():
    if request.method == "POST":
        s = Supplier(
            name=request.form.get("name"),
            contact_person=request.form.get("contact_person"),
            phone=request.form.get("phone"),
            email=request.form.get("email"),
            address=request.form.get("address"),
        )
        db.session.add(s)
        db.session.commit()
        flash("거래처가 등록되었습니다.", "success")
        return redirect(url_for("supplier_list"))
    return render_template("purchase/supplier_form.html", supplier=None)


@app.route("/purchase/suppliers/<int:supplier_id>/edit", methods=["GET", "POST"])
@login_required
def supplier_edit(supplier_id):
    s = db.get_or_404(Supplier, supplier_id)
    if request.method == "POST":
        s.name = request.form.get("name")
        s.contact_person = request.form.get("contact_person")
        s.phone = request.form.get("phone")
        s.email = request.form.get("email")
        s.address = request.form.get("address")
        db.session.commit()
        flash("거래처 정보가 수정되었습니다.", "success")
        return redirect(url_for("supplier_list"))
    return render_template("purchase/supplier_form.html", supplier=s)


@app.route("/purchase/orders")
@login_required
def order_list():
    orders = PurchaseOrder.query.order_by(PurchaseOrder.id.desc()).all()
    return render_template("purchase/list.html", orders=orders)


@app.route("/purchase/orders/new", methods=["GET", "POST"])
@login_required
def order_new():
    suppliers = Supplier.query.order_by(Supplier.name).all()
    items = InventoryItem.query.order_by(InventoryItem.name).all()
    if request.method == "POST":
        order = PurchaseOrder(
            supplier_id=int(request.form.get("supplier_id")),
            order_date=parse_date(request.form.get("order_date")) or date.today(),
            memo=request.form.get("memo"),
        )
        db.session.add(order)
        db.session.flush()

        item_ids = request.form.getlist("item_id")
        quantities = request.form.getlist("quantity")
        unit_prices = request.form.getlist("unit_price")
        for iid, qty, price in zip(item_ids, quantities, unit_prices):
            if not iid or not qty:
                continue
            line = PurchaseOrderLine(
                order_id=order.id,
                item_id=int(iid),
                quantity=int(qty),
                unit_price=int(price or 0),
            )
            db.session.add(line)
        db.session.commit()
        flash("발주서가 등록되었습니다.", "success")
        return redirect(url_for("order_list"))
    return render_template("purchase/form.html", suppliers=suppliers, items=items)


@app.route("/purchase/orders/<int:order_id>")
@login_required
def order_detail(order_id):
    order = db.get_or_404(PurchaseOrder, order_id)
    return render_template("purchase/detail.html", order=order)


@app.route("/purchase/orders/<int:order_id>/receive", methods=["POST"])
@login_required
def order_receive(order_id):
    order = db.get_or_404(PurchaseOrder, order_id)
    if order.status == "발주":
        for line in order.lines:
            line.item.current_stock += line.quantity
        order.status = "입고완료"
        db.session.commit()
        flash("입고 처리되어 재고에 반영되었습니다.", "success")
    return redirect(url_for("order_detail", order_id=order.id))


@app.route("/purchase/orders/<int:order_id>/cancel", methods=["POST"])
@login_required
def order_cancel(order_id):
    order = db.get_or_404(PurchaseOrder, order_id)
    if order.status == "발주":
        order.status = "취소"
        db.session.commit()
        flash("발주가 취소되었습니다.", "info")
    return redirect(url_for("order_detail", order_id=order.id))


# ---------------- 회계/전표 ----------------
@app.route("/accounting")
@login_required
def voucher_list():
    vouchers = Voucher.query.order_by(Voucher.date.desc(), Voucher.id.desc()).all()
    total_amount = sum(v.amount for v in vouchers)
    return render_template("accounting/list.html", vouchers=vouchers, total_amount=total_amount)


@app.route("/accounting/new", methods=["GET", "POST"])
@login_required
def voucher_new():
    if request.method == "POST":
        v = Voucher(
            date=parse_date(request.form.get("date")) or date.today(),
            type=request.form.get("type"),
            debit_account=request.form.get("debit_account"),
            credit_account=request.form.get("credit_account"),
            amount=int(request.form.get("amount") or 0),
            description=request.form.get("description"),
        )
        db.session.add(v)
        db.session.commit()
        flash("전표가 등록되었습니다.", "success")
        return redirect(url_for("voucher_list"))
    return render_template("accounting/form.html", voucher=None)


@app.route("/accounting/<int:voucher_id>/delete", methods=["POST"])
@login_required
def voucher_delete(voucher_id):
    v = db.get_or_404(Voucher, voucher_id)
    db.session.delete(v)
    db.session.commit()
    flash("전표가 삭제되었습니다.", "info")
    return redirect(url_for("voucher_list"))


# ---------------- 인사/급여 (관리자 전용) ----------------
@app.route("/hr/employees")
@login_required
@admin_required
def employee_list():
    employees = Employee.query.order_by(Employee.id.desc()).all()
    return render_template("hr/list.html", employees=employees)


@app.route("/hr/employees/new", methods=["GET", "POST"])
@login_required
@admin_required
def employee_new():
    if request.method == "POST":
        e = Employee(
            name=request.form.get("name"),
            department=request.form.get("department"),
            position=request.form.get("position"),
            phone=request.form.get("phone"),
            email=request.form.get("email"),
            hire_date=parse_date(request.form.get("hire_date")),
            base_salary=int(request.form.get("base_salary") or 0),
            status=request.form.get("status") or "재직",
            memo=request.form.get("memo"),
        )
        db.session.add(e)
        db.session.commit()
        flash("직원이 등록되었습니다.", "success")
        return redirect(url_for("employee_list"))
    return render_template("hr/form.html", employee=None)


@app.route("/hr/employees/<int:employee_id>/edit", methods=["GET", "POST"])
@login_required
@admin_required
def employee_edit(employee_id):
    e = db.get_or_404(Employee, employee_id)
    if request.method == "POST":
        e.name = request.form.get("name")
        e.department = request.form.get("department")
        e.position = request.form.get("position")
        e.phone = request.form.get("phone")
        e.email = request.form.get("email")
        e.hire_date = parse_date(request.form.get("hire_date"))
        e.base_salary = int(request.form.get("base_salary") or 0)
        e.status = request.form.get("status") or "재직"
        e.memo = request.form.get("memo")
        db.session.commit()
        flash("직원 정보가 수정되었습니다.", "success")
        return redirect(url_for("employee_list"))
    return render_template("hr/form.html", employee=e)


DEFAULT_PAY_ITEMS = ["기본급", "식대", "차량유지비", "육아수당", "인센티브"]


@app.route("/hr/payroll")
@login_required
@admin_required
def payroll_list():
    month = request.args.get("month") or date.today().strftime("%Y-%m")
    payrolls = Payroll.query.filter_by(year_month=month).order_by(Payroll.id.desc()).all()

    all_months = [r[0] for r in db.session.query(Payroll.year_month).distinct().order_by(Payroll.year_month.desc()).all()]
    if month not in all_months:
        all_months = [month] + all_months

    total_gross = sum(p.gross_pay for p in payrolls)
    total_deduction = sum(p.deduction_total for p in payrolls)
    total_net = sum(p.net_pay for p in payrolls)

    return render_template(
        "hr/payroll.html",
        payrolls=payrolls, month=month, all_months=all_months,
        total_gross=total_gross, total_deduction=total_deduction, total_net=total_net,
    )


@app.route("/hr/payroll/new", methods=["GET", "POST"])
@login_required
@admin_required
def payroll_new():
    employees = Employee.query.filter_by(status="재직").order_by(Employee.name).all()
    if request.method == "POST":
        p = Payroll(
            employee_id=int(request.form.get("employee_id")),
            year_month=request.form.get("year_month"),
            paid_date=parse_date(request.form.get("paid_date")),
            memo=request.form.get("memo"),
        )
        db.session.add(p)
        db.session.flush()

        names = request.form.getlist("line_name")
        categories = request.form.getlist("line_category")
        amounts = request.form.getlist("line_amount")
        for name, cat, amt in zip(names, categories, amounts):
            if not name or not amt:
                continue
            db.session.add(PayrollLine(payroll_id=p.id, name=name, category=cat, amount=int(amt)))

        db.session.commit()
        flash("급여 내역이 등록되었습니다.", "success")
        return redirect(url_for("payroll_list", month=p.year_month))
    return render_template("hr/payroll_form.html", employees=employees, default_items=DEFAULT_PAY_ITEMS,
                            default_month=date.today().strftime("%Y-%m"))


@app.route("/hr/payroll/<int:payroll_id>")
@login_required
@admin_required
def payroll_detail(payroll_id):
    p = db.get_or_404(Payroll, payroll_id)
    return render_template("hr/payroll_detail.html", p=p)


@app.route("/hr/payroll/<int:payroll_id>/delete", methods=["POST"])
@login_required
@admin_required
def payroll_delete(payroll_id):
    p = db.get_or_404(Payroll, payroll_id)
    month = p.year_month
    db.session.delete(p)
    db.session.commit()
    flash("급여 내역이 삭제되었습니다.", "info")
    return redirect(url_for("payroll_list", month=month))


@app.route("/hr/payroll/<int:payroll_id>/send-email", methods=["POST"])
@login_required
@admin_required
def payroll_send_email(payroll_id):
    p = db.get_or_404(Payroll, payroll_id)
    ok, message = send_payslip_email(p)
    if ok:
        p.email_sent_at = datetime.now()
        db.session.commit()
        flash(f"{p.employee.name}님에게 급여명세서를 발송했습니다.", "success")
    else:
        flash(message, "danger")
    return redirect(url_for("payroll_detail", payroll_id=p.id))


@app.route("/hr/payroll/bulk-send-email", methods=["POST"])
@login_required
@admin_required
def payroll_bulk_send_email():
    month = request.form.get("month")
    payrolls = Payroll.query.filter_by(year_month=month).all()
    success, fail = 0, []
    for p in payrolls:
        ok, message = send_payslip_email(p)
        if ok:
            p.email_sent_at = datetime.now()
            success += 1
        else:
            fail.append(f"{p.employee.name}: {message}")
    db.session.commit()
    if success:
        flash(f"{success}건 발송 완료.", "success")
    if fail:
        flash("발송 실패 - " + " / ".join(fail), "danger")
    return redirect(url_for("payroll_list", month=month))


# ---------------- 사용자 계정 관리 (관리자 전용) ----------------
@app.route("/admin/users")
@login_required
@admin_required
def user_list():
    users = User.query.order_by(User.id.desc()).all()
    return render_template("admin/users.html", users=users)


@app.route("/admin/users/new", methods=["GET", "POST"])
@login_required
@admin_required
def user_new():
    employees = Employee.query.order_by(Employee.name).all()
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        if User.query.filter_by(username=username).first():
            flash("이미 존재하는 아이디입니다.", "danger")
            return render_template("admin/user_form.html", employees=employees)
        u = User(
            username=username,
            name=request.form.get("name"),
            role=request.form.get("role") or "직원",
            employee_id=int(request.form.get("employee_id")) if request.form.get("employee_id") else None,
        )
        u.set_password(request.form.get("password") or "0000")
        db.session.add(u)
        db.session.commit()
        flash("계정이 생성되었습니다.", "success")
        return redirect(url_for("user_list"))
    return render_template("admin/user_form.html", employees=employees)


# ---------------- 환자관리 / 만족도조사 ----------------
@app.route("/patients")
@login_required
def patient_list():
    patients = Patient.query.order_by(Patient.id.desc()).all()
    return render_template("patients/list.html", patients=patients)


@app.route("/patients/new", methods=["GET", "POST"])
@login_required
def patient_new():
    if request.method == "POST":
        p = Patient(
            name=request.form.get("name"),
            birth_date=parse_date(request.form.get("birth_date")),
            gender=request.form.get("gender"),
            phone=request.form.get("phone"),
            first_visit_date=parse_date(request.form.get("first_visit_date")),
            memo=request.form.get("memo"),
        )
        db.session.add(p)
        db.session.commit()
        flash("환자가 등록되었습니다.", "success")
        return redirect(url_for("patient_list"))
    return render_template("patients/form.html", patient=None)


@app.route("/patients/<int:patient_id>/edit", methods=["GET", "POST"])
@login_required
def patient_edit(patient_id):
    p = db.get_or_404(Patient, patient_id)
    if request.method == "POST":
        p.name = request.form.get("name")
        p.birth_date = parse_date(request.form.get("birth_date"))
        p.gender = request.form.get("gender")
        p.phone = request.form.get("phone")
        p.first_visit_date = parse_date(request.form.get("first_visit_date"))
        p.memo = request.form.get("memo")
        db.session.commit()
        flash("환자 정보가 수정되었습니다.", "success")
        return redirect(url_for("patient_list"))
    return render_template("patients/form.html", patient=p)


@app.route("/patients/surveys")
@login_required
def survey_list():
    surveys = SatisfactionSurvey.query.order_by(SatisfactionSurvey.visit_date.desc(), SatisfactionSurvey.id.desc()).all()
    avg_score = db.session.query(db.func.avg(SatisfactionSurvey.score)).scalar()
    avg_score = round(avg_score, 2) if avg_score else None
    return render_template("patients/survey_list.html", surveys=surveys, avg_score=avg_score)


@app.route("/patients/surveys/new", methods=["GET", "POST"])
@login_required
def survey_new():
    patients = Patient.query.order_by(Patient.name).all()
    if request.method == "POST":
        s = SatisfactionSurvey(
            patient_id=int(request.form.get("patient_id")),
            visit_date=parse_date(request.form.get("visit_date")) or date.today(),
            treatment_type=request.form.get("treatment_type"),
            score=int(request.form.get("score") or 0),
            staff_in_charge=request.form.get("staff_in_charge"),
            comment=request.form.get("comment"),
        )
        db.session.add(s)
        db.session.commit()
        flash("만족도조사가 등록되었습니다.", "success")
        return redirect(url_for("survey_list"))
    return render_template("patients/survey_form.html", patients=patients)


def ensure_db():
    """DB 테이블 생성 + 최초 관리자 계정 생성.
    로컬(python app.py)과 배포(gunicorn) 양쪽에서 모두 실행되도록 임포트 시점에 호출합니다."""
    with app.app_context():
        db.create_all()
        if not User.query.filter_by(username="admin").first():
            admin = User(username="admin", name="관리자", role="관리자")
            admin.set_password(os.environ.get("ADMIN_INITIAL_PASSWORD", "admin1234"))
            db.session.add(admin)
            db.session.commit()


ensure_db()

if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5050)
