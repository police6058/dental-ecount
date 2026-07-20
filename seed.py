"""샘플 데이터 생성 스크립트. python seed.py 로 실행."""
from datetime import date, timedelta
from app import app
from models import (
    db, User, Employee, Payroll, PayrollLine, InventoryItem,
    Supplier, PurchaseOrder, PurchaseOrderLine, Voucher, Patient, SatisfactionSurvey
)

with app.app_context():
    db.create_all()

    if not User.query.filter_by(username="admin").first():
        admin = User(username="admin", name="관리자", role="관리자")
        admin.set_password("admin1234")
        db.session.add(admin)

    if Employee.query.count() == 0:
        emps = [
            Employee(name="김민지", department="진료부", position="치과의사", phone="010-1111-2222",
                      email="minji.kim@example.com", hire_date=date(2021, 3, 2), base_salary=6500000, status="재직"),
            Employee(name="박서연", department="간호부", position="치위생사", phone="010-2222-3333",
                      email="seoyeon.park@example.com", hire_date=date(2022, 6, 1), base_salary=3000000, status="재직"),
            Employee(name="이도현", department="원무과", position="원무팀장", phone="010-3333-4444",
                      email="dohyun.lee@example.com", hire_date=date(2020, 1, 15), base_salary=3200000, status="재직"),
        ]
        db.session.add_all(emps)
        db.session.flush()

        if not User.query.filter_by(username="dohyun").first():
            staff_user = User(username="dohyun", name="이도현", role="직원", employee_id=emps[2].id)
            staff_user.set_password("0000")
            db.session.add(staff_user)

        p1 = Payroll(employee_id=emps[0].id, year_month="2026-06", paid_date=date(2026, 6, 25))
        p2 = Payroll(employee_id=emps[1].id, year_month="2026-06", paid_date=date(2026, 6, 25))
        db.session.add_all([p1, p2])
        db.session.flush()
        db.session.add_all([
            PayrollLine(payroll_id=p1.id, name="기본급", category="지급", amount=6500000),
            PayrollLine(payroll_id=p1.id, name="식대", category="지급", amount=200000),
            PayrollLine(payroll_id=p1.id, name="인센티브", category="지급", amount=300000),
            PayrollLine(payroll_id=p1.id, name="국민연금", category="공제", amount=350000),
            PayrollLine(payroll_id=p1.id, name="건강보험", category="공제", amount=150000),

            PayrollLine(payroll_id=p2.id, name="기본급", category="지급", amount=3000000),
            PayrollLine(payroll_id=p2.id, name="식대", category="지급", amount=200000),
            PayrollLine(payroll_id=p2.id, name="차량유지비", category="지급", amount=100000),
            PayrollLine(payroll_id=p2.id, name="국민연금", category="공제", amount=180000),
        ])

    if InventoryItem.query.count() == 0:
        items = [
            InventoryItem(code="IMP-001", name="임플란트 픽스처", category="임플란트재료", unit="개",
                           unit_price=150000, current_stock=8, safety_stock=10),
            InventoryItem(code="MAT-010", name="글라스아이오노머 시멘트", category="보철재료", unit="box",
                           unit_price=45000, current_stock=15, safety_stock=5),
            InventoryItem(code="CON-020", name="일회용 니들", category="소모품", unit="box",
                           unit_price=8000, current_stock=30, safety_stock=10),
            InventoryItem(code="DRG-005", name="국소마취제", category="약품", unit="box",
                           unit_price=32000, current_stock=4, safety_stock=6),
        ]
        db.session.add_all(items)

    if Supplier.query.count() == 0:
        sup = Supplier(name="덴탈코리아", contact_person="최영수", phone="02-123-4567",
                        email="sales@dentalkorea.com", address="서울시 강남구")
        db.session.add(sup)
        db.session.flush()
        order = PurchaseOrder(supplier_id=sup.id, order_date=date.today() - timedelta(days=3), status="발주", memo="6월 정기 발주")
        db.session.add(order)
        db.session.flush()
        item = InventoryItem.query.filter_by(code="DRG-005").first()
        if item:
            db.session.add(PurchaseOrderLine(order_id=order.id, item_id=item.id, quantity=10, unit_price=32000))

    if Voucher.query.count() == 0:
        db.session.add_all([
            Voucher(date=date.today() - timedelta(days=1), type="매출", debit_account="현금",
                     credit_account="진료수익", amount=850000, description="임플란트 시술 수납"),
            Voucher(date=date.today() - timedelta(days=2), type="매입", debit_account="소모품비",
                     credit_account="미지급금", amount=120000, description="소모품 구매"),
        ])

    if Patient.query.count() == 0:
        patients = [
            Patient(name="정하윤", birth_date=date(1990, 5, 12), gender="여", phone="010-5555-6666",
                     first_visit_date=date(2025, 1, 10)),
            Patient(name="오준서", birth_date=date(1985, 11, 3), gender="남", phone="010-6666-7777",
                     first_visit_date=date(2024, 8, 20)),
        ]
        db.session.add_all(patients)
        db.session.flush()
        db.session.add_all([
            SatisfactionSurvey(patient_id=patients[0].id, visit_date=date.today() - timedelta(days=1),
                                 treatment_type="임플란트", score=5, staff_in_charge="김민지", comment="친절하고 설명이 자세했어요."),
            SatisfactionSurvey(patient_id=patients[1].id, visit_date=date.today() - timedelta(days=5),
                                 treatment_type="스케일링", score=4, staff_in_charge="박서연", comment="대기시간이 조금 길었어요."),
        ])

    db.session.commit()
    print("샘플 데이터 생성 완료.")
