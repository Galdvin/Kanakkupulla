"""
Tests for Phase 3:
- Budget creation, category allocation, and utilization status calculation
- Savings goal creation and contribution tracking
- Investment creation, valuation updates, and portfolio summary
- Loan creation, mathematical EMI calculation formula, and EMI payments
"""
from datetime import date
import pytest
from core.authentication import AuthService
from core.budget_service import BudgetService
from core.savings_service import SavingsService
from core.investment_service import InvestmentService
from core.loan_service import LoanService
from core.accounting_service import AccountService
from core.user_service import UserService
from config.constants import AccountType

@pytest.fixture(autouse=True)
def setup_auth():
    AuthService.login("admin", "admin123")
    yield
    AuthService.logout()

def test_budget_service():
    ok, msg, budget = BudgetService.create_budget(
        name="Nov 2026 Household Budget",
        period_type="Monthly",
        start_date=date(2026, 11, 1),
        end_date=date(2026, 11, 30),
        total_budget_paise=5000000, # ₹50,000
        category_allocations={}
    )
    assert ok is True
    assert budget.total_budget_paise == 5000000

    status = BudgetService.get_budget_status(budget.id)
    assert status is not None
    assert status["total_budget_paise"] == 5000000
    assert status["is_exceeded"] is False

    # Update budget cap & category allocations
    from core.category_service import CategoryService
    cat = CategoryService.get_all_categories()[0]
    u_ok, u_msg, updated = BudgetService.update_budget(
        budget_id=budget.id,
        name="Nov 2026 Revised Budget",
        period_type="Monthly",
        start_date=date(2026, 11, 1),
        end_date=date(2026, 11, 30),
        total_budget_paise=6000000, # ₹60,000
        category_allocations={cat.id: 1500000},
    )
    assert u_ok is True, u_msg
    assert updated.name == "Nov 2026 Revised Budget"
    st2 = BudgetService.get_budget_status(budget.id)
    assert st2["total_budget_paise"] == 6000000
    assert st2["total_allotted_paise"] == 1500000
    assert st2["allocation_hint"] == "Revenue Saver Budget"
    assert len(st2["category_breakdown"]) == 1
    assert st2["category_breakdown"][0]["allocated_paise"] == 1500000

    # Verify Perfect Budget & Higher Budget hints
    assert BudgetService.get_allocation_hint(6000000, 6000000)[0] == "Perfect Budget"
    assert BudgetService.get_allocation_hint(7500000, 6000000)[0] == "Higher Budget"


def test_category_add_edit_delete():
    from core.category_service import CategoryService
    ok, msg, cat = CategoryService.create_category("Pet Care", category_type="Expense")
    assert ok is True, msg
    assert cat.name == "Pet Care"

    u_ok, u_msg, updated = CategoryService.update_category(cat.id, "Pet Supplies")
    assert u_ok is True, u_msg
    assert updated.name == "Pet Supplies"
    names = [c.name for c in CategoryService.get_all_categories()]
    assert "Pet Supplies" in names and "Pet Care" not in names

    d_ok, d_msg = CategoryService.delete_category(cat.id)
    assert d_ok is True, d_msg
    names_after = [c.name for c in CategoryService.get_all_categories()]
    assert "Pet Supplies" not in names_after

def test_savings_service():
    from core.family_service import FamilyService
    member = FamilyService.get_all_members()[0]
    ok, msg, goal = SavingsService.create_goal(
        family_member_id=member.id,
        goal_name="Emergency Contingency Fund",
        target_amount_paise=20000000, # ₹2,00,000
        start_date=date.today(),
        target_date=date(2027, 12, 31),
        monthly_contribution_paise=1000000 # ₹10,000
    )
    assert ok is True

    # Make contribution
    contrib_ok, _ = SavingsService.record_contribution(
        goal_id=goal.id,
        amount_paise=2500000, # ₹25,000
        contribution_date=date.today(),
        notes="Bonus allocation"
    )
    assert contrib_ok is True

    all_goals = SavingsService.get_all_goals()
    saved_goal = [g for g in all_goals if g.id == goal.id][0]
    assert saved_goal.current_amount_paise == 2500000

def test_investment_service():
    from core.family_service import FamilyService
    member = FamilyService.get_all_members()[0]
    ok, msg, inv = InvestmentService.add_investment(
        family_member_id=member.id,
        investment_name="Nifty 50 Index Fund",
        investment_type="Mutual Funds",
        invested_amount_paise=5000000, # ₹50,000
        current_value_paise=5500000,   # ₹55,000 (10% gain)
        investment_date=date.today()
    )
    assert ok is True

    summary = InvestmentService.get_portfolio_summary()
    assert summary["total_invested_paise"] >= 5000000
    assert summary["unrealized_gain_paise"] >= 500000

def test_loan_emi_calculation_and_payment():
    # Test formula accuracy for ₹10,00,000 (100000000 paise) @ 9.0% for 120 months (10 years)
    # Expected EMI approx ₹12,668
    emi = LoanService.calculate_emi_paise(100000000, 9.0, 120)
    assert 1260000 <= emi <= 1270000 # Within paise precision (~₹12,668)

    # Create Loan
    ok, msg, loan = LoanService.create_loan(
        loan_name="Car Loan HDFC",
        lender="HDFC Bank",
        principal_amount_paise=50000000, # ₹5,00,000
        interest_rate_percent=8.5,
        loan_start_date=date.today(),
        tenure_months=60
    )
    assert ok is True
    assert loan.outstanding_principal_paise == 50000000

    # Record EMI payment
    _, _, pay_acc = AccountService.create_account("Loan Pay Acc", AccountType.SAVINGS.value, 10000000)
    pay_ok, _ = LoanService.record_emi_payment(
        loan_id=loan.id,
        amount_paise=loan.emi_amount_paise,
        payment_date=date.today(),
        account_id=pay_acc.id
    )
    assert pay_ok is True
    updated_loan = [l for l in LoanService.get_all_loans() if l.id == loan.id][0]
    assert updated_loan.outstanding_principal_paise < 50000000


def test_loan_schedule_overdue_pending_and_excess_principal():
    ok, _, loan = LoanService.create_loan(
        loan_name="Home Loan Test",
        lender="Repco Finance",
        principal_amount_paise=250000000, # ₹25,00,000
        interest_rate_percent=8.7,
        loan_start_date=date(2026, 9, 10),
        tenure_months=300,
        emi_due_day=10,
    )
    assert ok is True

    _, _, pay_acc = AccountService.create_account("HDFC Savings", AccountType.SAVINGS.value, 50000000)

    # Pay EMI #1 with excess payment (+₹5,00,000 -> total 25,20,729 paise -> prin ₹7,082.29)
    excess_total_paise = loan.emi_amount_paise + 473856
    pay_ok, msg = LoanService.record_emi_payment(
        loan_id=loan.id,
        amount_paise=excess_total_paise,
        payment_date=date(2026, 10, 10),
        account_id=pay_acc.id,
        payment_method="Auto Debit / ECS",
        reference="UTR-OCT-01",
    )
    assert pay_ok is True, msg

    # Evaluate schedule as of 2026-12-04: Oct 10 is PAID, Nov 10 is OVERDUE, Dec 10 onward is PENDING
    data = LoanService.get_loan_ledger_and_schedule(loan.id, as_of_date=date(2026, 12, 4))
    history = data["payment_history"]
    schedule = data["schedule"]
    summary = data["summary"]

    assert len(history) == 1
    assert history[0]["excess_paise"] == 473856
    assert history[0]["principal_paise"] > (loan.emi_amount_paise - history[0]["interest_paise"])
    assert history[0]["balance_principal_paise"] == 250000000 - history[0]["principal_paise"]

    assert schedule[0]["installment_no"] == 1
    assert schedule[0]["due_date"] == date(2026, 10, 10)
    assert schedule[0]["status"] == "PAID"
    assert schedule[0]["excess_paise"] == 473856
    assert schedule[0]["balance_principal_paise"] == history[0]["balance_principal_paise"]

    assert schedule[1]["installment_no"] == 2
    assert schedule[1]["due_date"] == date(2026, 11, 10)
    assert schedule[1]["status"] == "OVERDUE"

    assert schedule[2]["installment_no"] == 3
    assert schedule[2]["due_date"] == date(2026, 12, 10)
    assert schedule[2]["status"] == "PENDING"

    assert summary["paid_count"] == 1
    assert summary["overdue_count"] == 1
    assert summary["total_excess_paise"] == 473856

    # Record pure principal prepayment (100% reduces principal, 0 interest)
    prepay_ok, _ = LoanService.record_emi_payment(
        loan_id=loan.id,
        amount_paise=1000000, # ₹10,000 extra prepayment
        payment_date=date(2026, 10, 20),
        account_id=pay_acc.id,
        is_prepayment=True,
    )
    assert prepay_ok is True
    data2 = LoanService.get_loan_ledger_and_schedule(loan.id, as_of_date=date(2026, 12, 4))
    assert len(data2["payment_history"]) == 2
    assert data2["payment_history"][1]["is_prepayment"] is True
    assert data2["payment_history"][1]["interest_paise"] == 0
    assert data2["payment_history"][1]["principal_paise"] == 1000000
    assert data2["summary"]["paid_count"] == 1 # Prepayment did not consume Nov EMI slot
    assert data2["summary"]["overdue_count"] == 1
    assert data2["summary"]["balance_principal_paise"] == history[0]["balance_principal_paise"] - 1000000
