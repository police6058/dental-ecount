from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()


class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    name = db.Column(db.String(50), nullable=False)
    role = db.Column(db.String(20), default="직원")  # 관리자 / 직원
    employee_id = db.Column(db.Integer, db.ForeignKey("employee.id"))

    employee = db.relationship("Employee", foreign_keys=[employee_id])

    def set_password(self, pw):
        self.password_hash = generate_password_hash(pw)

    def check_password(self, pw):
        return check_password_hash(self.password_hash, pw)

    @property
    def is_admin(self):
        return self.role == "관리자"


# ---------------- 인사/급여 ----------------
class Employee(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), nullable=False)
    department = db.Column(db.String(50))  # 진료부/원무과/간호부 등
    position = db.Column(db.String(50))  # 직급
    phone = db.Column(db.String(30))
    email = db.Column(db.String(120))
    hire_date = db.Column(db.Date)
    base_salary = db.Column(db.Integer, default=0)
    status = db.Column(db.String(20), default="재직")  # 재직/휴직/퇴사
    memo = db.Column(db.Text)

    payrolls = db.relationship("Payroll", backref="employee", cascade="all, delete-orphan",
                                foreign_keys="Payroll.employee_id")


class Payroll(db.Model):
    """한 직원의 특정 월 급여 헤더. 세부 항목은 PayrollLine 에 자유롭게 담는다."""
    id = db.Column(db.Integer, primary_key=True)
    employee_id = db.Column(db.Integer, db.ForeignKey("employee.id"), nullable=False)
    year_month = db.Column(db.String(7), nullable=False)  # YYYY-MM
    paid_date = db.Column(db.Date)
    memo = db.Column(db.Text)
    email_sent_at = db.Column(db.DateTime)

    lines = db.relationship("PayrollLine", backref="payroll", cascade="all, delete-orphan",
                             order_by="PayrollLine.id")

    @property
    def gross_pay(self):
        """총지급액 (지급 항목 합계)"""
        return sum(l.amount for l in self.lines if l.category == "지급")

    @property
    def deduction_total(self):
        """공제 총액"""
        return sum(l.amount for l in self.lines if l.category == "공제")

    @property
    def net_pay(self):
        """실지급액"""
        return self.gross_pay - self.deduction_total


class PayrollLine(db.Model):
    """기본급/식대/차량유지비/육아수당/인센티브 등 자유 입력 가능한 급여 세부 항목"""
    id = db.Column(db.Integer, primary_key=True)
    payroll_id = db.Column(db.Integer, db.ForeignKey("payroll.id"), nullable=False)
    name = db.Column(db.String(50), nullable=False)  # 예: 기본급, 식대, 차량유지비, 육아수당, 인센티브
    category = db.Column(db.String(10), nullable=False, default="지급")  # 지급 / 공제
    amount = db.Column(db.Integer, nullable=False, default=0)


# ---------------- 재고(구매관리용 품목 데이터) ----------------
class InventoryItem(db.Model):
    """현재 UI상 별도 품목관리 화면은 없지만, 구매관리(발주서)에서 품목을 선택하기 위해 유지."""
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(30), unique=True)
    name = db.Column(db.String(100), nullable=False)
    category = db.Column(db.String(50))
    unit = db.Column(db.String(20), default="개")
    unit_price = db.Column(db.Integer, default=0)
    current_stock = db.Column(db.Integer, default=0)
    safety_stock = db.Column(db.Integer, default=0)
    memo = db.Column(db.Text)


# ---------------- 구매관리 ----------------
class Supplier(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    contact_person = db.Column(db.String(50))
    phone = db.Column(db.String(30))
    email = db.Column(db.String(100))
    address = db.Column(db.String(200))

    orders = db.relationship("PurchaseOrder", backref="supplier", cascade="all, delete-orphan")


class PurchaseOrder(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    supplier_id = db.Column(db.Integer, db.ForeignKey("supplier.id"), nullable=False)
    order_date = db.Column(db.Date, default=datetime.today)
    status = db.Column(db.String(20), default="발주")  # 발주/입고완료/취소
    memo = db.Column(db.Text)

    lines = db.relationship("PurchaseOrderLine", backref="order", cascade="all, delete-orphan")

    @property
    def total_amount(self):
        return sum(l.amount for l in self.lines)


class PurchaseOrderLine(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey("purchase_order.id"), nullable=False)
    item_id = db.Column(db.Integer, db.ForeignKey("inventory_item.id"), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    unit_price = db.Column(db.Integer, default=0)

    item = db.relationship("InventoryItem")

    @property
    def amount(self):
        return self.quantity * self.unit_price


# ---------------- 회계/전표 ----------------
class Voucher(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Date, default=datetime.today)
    type = db.Column(db.String(20), default="일반")  # 매출/매입/일반
    debit_account = db.Column(db.String(50))
    credit_account = db.Column(db.String(50))
    amount = db.Column(db.Integer, nullable=False)
    description = db.Column(db.String(200))


# ---------------- 환자관리 / 만족도조사 ----------------
class Patient(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), nullable=False)
    birth_date = db.Column(db.Date)
    gender = db.Column(db.String(5))
    phone = db.Column(db.String(30))
    first_visit_date = db.Column(db.Date)
    memo = db.Column(db.Text)

    surveys = db.relationship("SatisfactionSurvey", backref="patient", cascade="all, delete-orphan")


class SatisfactionSurvey(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey("patient.id"), nullable=False)
    visit_date = db.Column(db.Date, default=datetime.today)
    treatment_type = db.Column(db.String(50))
    score = db.Column(db.Integer, nullable=False)  # 1~5
    staff_in_charge = db.Column(db.String(50))
    comment = db.Column(db.Text)
