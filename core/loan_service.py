"""
Loan & EMI Management Service:
Handles accurate EMI calculation using standard financial amortization formulas,
loan tracking, EMI payments, principal/interest breakdown, and liability reduction.
"""
from typing import List, Optional, Tuple, Dict
from datetime import date
import calendar
import math
from database.connection import SessionLocal
from database.models import Loan, LoanPayment, Account, FamilyMember, AuditLog
from config.constants import LoanStatus
from core.authentication import AuthService

class LoanService:
    @staticmethod
    def calculate_emi_paise(principal_paise: int, annual_rate_pct: float, tenure_months: int) -> int:
        """
        Calculates monthly EMI using standard amortization formula:
        EMI = [P x R x (1+R)^N]/[(1+R)^N-1]
        """
        if annual_rate_pct <= 0 or tenure_months <= 0:
            return int(round(principal_paise / max(1, tenure_months)))

        monthly_rate = (annual_rate_pct / 100.0) / 12.0
        p = float(principal_paise)
        r = monthly_rate
        n = tenure_months

        try:
            factor = math.pow(1 + r, n)
            emi = (p * r * factor) / (factor - 1)
            return int(round(emi))
        except (OverflowError, ZeroDivisionError):
            return int(round(principal_paise / max(1, tenure_months)))

    @staticmethod
    def create_loan(
        loan_name: str,
        lender: str,
        principal_amount_paise: int,
        interest_rate_percent: float,
        loan_start_date: date,
        tenure_months: int,
        family_member_id: Optional[int] = None,
        emi_due_day: int = 5,
        notes: Optional[str] = None
    ) -> Tuple[bool, str, Optional[Loan]]:
        if not AuthService.can_modify_transactions():
            return False, "Unauthorized", None

        loan_name = loan_name.strip()
        if not loan_name:
            return False, "Loan name is required", None

        if principal_amount_paise <= 0:
            return False, "Principal amount must be positive", None

        if tenure_months <= 0:
            return False, "Tenure must be at least 1 month", None

        emi_paise = LoanService.calculate_emi_paise(principal_amount_paise, interest_rate_percent, tenure_months)

        db = SessionLocal()
        try:
            if family_member_id is not None:
                member = db.query(FamilyMember).filter_by(id=family_member_id).first()
                if not member:
                    return False, "Selected family member not found", None

            loan = Loan(
                loan_name=loan_name,
                lender=lender.strip(),
                principal_amount_paise=principal_amount_paise,
                interest_rate_percent=interest_rate_percent,
                loan_start_date=loan_start_date,
                tenure_months=tenure_months,
                family_member_id=family_member_id,
                emi_amount_paise=emi_paise,
                emi_due_day=emi_due_day,
                outstanding_principal_paise=principal_amount_paise,
                status=LoanStatus.ACTIVE.value,
                notes=notes
            )
            db.add(loan)
            db.commit()
            db.refresh(loan)
            db.expunge(loan)
            try:
                from core.events import AppEvents
                AppEvents.data_changed.emit()
            except Exception:
                pass
            return True, "Loan created successfully", loan
        except Exception as e:
            db.rollback()
            return False, str(e), None
        finally:
            db.close()

    @staticmethod
    def record_emi_payment(
        loan_id: int,
        amount_paise: int,
        payment_date: date,
        account_id: int,
        payment_method: str = "Bank Transfer",
        reference: Optional[str] = None,
        is_prepayment: bool = False
    ) -> Tuple[bool, str]:
        if not AuthService.can_modify_transactions():
            return False, "Unauthorized"

        if amount_paise <= 0:
            return False, "Payment amount must be positive"

        db = SessionLocal()
        try:
            loan = db.query(Loan).filter_by(id=loan_id).first()
            acc = db.query(Account).filter_by(id=account_id).first()

            if not loan or not acc:
                return False, "Invalid loan or payment account"

            # 1. Deduct from paying account
            acc.current_balance_paise -= amount_paise

            # 2. Amortization interest vs principal breakdown
            if is_prepayment:
                interest_component = 0
                principal_component = amount_paise
            else:
                monthly_rate = (loan.interest_rate_percent / 100.0) / 12.0
                interest_component = int(round(loan.outstanding_principal_paise * monthly_rate))
                # Interest cannot exceed total payment
                interest_component = min(interest_component, amount_paise)
                principal_component = max(0, amount_paise - interest_component)

            # 3. Reduce outstanding principal
            loan.outstanding_principal_paise = max(0, loan.outstanding_principal_paise - principal_component)
            if loan.outstanding_principal_paise == 0:
                loan.status = LoanStatus.CLOSED.value

            # 4. Record loan payment history
            payment = LoanPayment(
                loan_id=loan_id,
                payment_date=payment_date,
                amount_paise=amount_paise,
                principal_component_paise=principal_component,
                interest_component_paise=interest_component,
                payment_method=payment_method,
                reference=reference
            )
            db.add(payment)

            db.commit()
            try:
                from core.events import AppEvents
                AppEvents.accounts_changed.emit()
                AppEvents.data_changed.emit()
            except Exception:
                pass
            return True, "EMI payment recorded successfully"
        except Exception as e:
            db.rollback()
            return False, str(e)
        finally:
            db.close()

    @staticmethod
    def delete_loan(loan_id: int) -> Tuple[bool, str]:
        if not AuthService.can_modify_transactions():
            return False, "Unauthorized"

        db = SessionLocal()
        try:
            loan = db.query(Loan).filter_by(id=loan_id).first()
            if not loan:
                return False, "Loan not found"
            db.delete(loan)
            db.commit()
            try:
                from core.events import AppEvents
                AppEvents.data_changed.emit()
            except Exception:
                pass
            return True, "Loan deleted successfully"
        except Exception as e:
            db.rollback()
            return False, str(e)
        finally:
            db.close()

    @staticmethod
    def get_all_loans(family_member_id: Optional[int] = None) -> List[Loan]:
        db = SessionLocal()
        try:
            query = db.query(Loan)
            if family_member_id is not None:
                query = query.filter((Loan.family_member_id == family_member_id) | (Loan.family_member_id == None))
            results = query.order_by(Loan.status, Loan.loan_name).all()
            for l in results:
                if l.family_member:
                    _ = l.family_member.name
                _ = l.payments
                db.expunge(l)
            return results
        finally:
            db.close()

    @staticmethod
    def get_loan_summary(family_member_id: Optional[int] = None) -> Dict:
        loans = LoanService.get_all_loans(family_member_id)
        active_loans = [l for l in loans if l.status == LoanStatus.ACTIVE.value]
        total_principal = sum(l.principal_amount_paise for l in loans)
        total_outstanding = sum(l.outstanding_principal_paise for l in active_loans)
        monthly_emi = sum(l.emi_amount_paise for l in active_loans)

        return {
            "total_principal_paise": total_principal,
            "total_outstanding_paise": total_outstanding,
            "monthly_emi_paise": monthly_emi,
            "total_loans_count": len(loans),
            "active_loans_count": len(active_loans),
            "closed_loans_count": len(loans) - len(active_loans)
        }

    @staticmethod
    def _add_months_with_due_day(start_date: date, months: int, due_day: int) -> date:
        total_months = (start_date.year * 12 + (start_date.month - 1)) + months
        year = total_months // 12
        month = (total_months % 12) + 1
        max_day = calendar.monthrange(year, month)[1]
        day = min(max(1, due_day), max_day)
        return date(year, month, day)

    @staticmethod
    def get_loan_ledger_and_schedule(loan_id: int, as_of_date: Optional[date] = None) -> Dict:
        """
        Builds chronological Paid EMI History (with running balance principal & excess)
        and full Repayment Schedule with PAID / OVERDUE / PENDING status.
        """
        today = as_of_date or date.today()
        db = SessionLocal()
        try:
            loan = db.query(Loan).filter_by(id=loan_id).first()
            if not loan:
                return {"payment_history": [], "schedule": [], "summary": {}}

            monthly_rate = (loan.interest_rate_percent / 100.0) / 12.0
            sorted_payments = sorted(loan.payments, key=lambda p: (p.payment_date, p.id))

            payment_history = []
            emi_payments = []
            prepayments = []
            running_bal = loan.principal_amount_paise

            for idx, p in enumerate(sorted_payments, start=1):
                expected_intr = int(round(running_bal * monthly_rate))
                is_prepay = (
                    p.interest_component_paise == 0
                    and loan.interest_rate_percent > 0
                    and expected_intr > 0
                )
                excess_paise = p.amount_paise if is_prepay else max(0, p.amount_paise - loan.emi_amount_paise)
                running_bal = max(0, running_bal - p.principal_component_paise)

                entry = {
                    "index": idx,
                    "payment_id": p.id,
                    "payment_date": p.payment_date,
                    "amount_paise": p.amount_paise,
                    "principal_paise": p.principal_component_paise,
                    "interest_paise": p.interest_component_paise,
                    "excess_paise": excess_paise,
                    "is_prepayment": is_prepay,
                    "balance_principal_paise": running_bal,
                    "payment_method": p.payment_method,
                    "reference": p.reference or "-",
                }
                payment_history.append(entry)
                if is_prepay:
                    prepayments.append(entry)
                else:
                    emi_payments.append(entry)

            # Build full repayment schedule reflecting recorded payments & reduced balance principal
            schedule = []
            sched_bal = loan.principal_amount_paise
            prepay_idx = 0

            for idx, emp in enumerate(emi_payments, start=1):
                due_date = LoanService._add_months_with_due_day(loan.loan_start_date, idx, loan.emi_due_day)
                # Apply any pure prepayments that occurred on or before this installment/next period
                prepay_prin = 0
                next_due = LoanService._add_months_with_due_day(loan.loan_start_date, idx + 1, loan.emi_due_day)
                cutoff = next_due if idx < len(emi_payments) else date.max
                while prepay_idx < len(prepayments) and prepayments[prepay_idx]["payment_date"] < cutoff:
                    prepay_prin += prepayments[prepay_idx]["principal_paise"]
                    prepay_idx += 1

                total_prin = emp["principal_paise"] + prepay_prin
                total_excess = emp["excess_paise"] + prepay_prin
                sched_bal = max(0, sched_bal - total_prin)

                schedule.append({
                    "installment_no": idx,
                    "due_date": due_date,
                    "emi_due_paise": loan.emi_amount_paise,
                    "paid_amount_paise": emp["amount_paise"] + prepay_prin,
                    "principal_paise": total_prin,
                    "interest_paise": emp["interest_paise"],
                    "excess_paise": total_excess,
                    "balance_principal_paise": sched_bal,
                    "status": "PAID",
                    "paid_date": emp["payment_date"],
                })

            # Anchor remaining forward schedule to authoritative DB outstanding principal
            bal = loan.outstanding_principal_paise
            paid_count = len(emi_payments)
            for k in range(paid_count + 1, loan.tenure_months + 1):
                if bal <= 0:
                    break
                due_date = LoanService._add_months_with_due_day(loan.loan_start_date, k, loan.emi_due_day)
                intr = int(round(bal * monthly_rate))
                if k == loan.tenure_months or (bal + intr) <= loan.emi_amount_paise:
                    emi_due = bal + intr
                    prin = bal
                else:
                    emi_due = loan.emi_amount_paise
                    prin = min(bal, max(0, emi_due - intr))
                bal = max(0, bal - prin)
                status = "OVERDUE" if due_date < today else "PENDING"
                schedule.append({
                    "installment_no": k,
                    "due_date": due_date,
                    "emi_due_paise": emi_due,
                    "paid_amount_paise": 0,
                    "principal_paise": prin,
                    "interest_paise": intr,
                    "excess_paise": 0,
                    "balance_principal_paise": bal,
                    "status": status,
                    "paid_date": None,
                })

            overdue_count = sum(1 for row in schedule if row["status"] == "OVERDUE")
            pending_count = sum(1 for row in schedule if row["status"] == "PENDING")
            total_paid_paise = sum(p["amount_paise"] for p in payment_history)
            total_principal_paid_paise = sum(p["principal_paise"] for p in payment_history)
            total_interest_paid_paise = sum(p["interest_paise"] for p in payment_history)
            total_excess_paise = sum(p["excess_paise"] for p in payment_history)

            return {
                "payment_history": payment_history,
                "schedule": schedule,
                "summary": {
                    "paid_count": paid_count,
                    "overdue_count": overdue_count,
                    "pending_count": pending_count,
                    "total_schedule_count": len(schedule),
                    "total_paid_paise": total_paid_paise,
                    "total_principal_paid_paise": total_principal_paid_paise,
                    "total_interest_paid_paise": total_interest_paid_paise,
                    "total_excess_paise": total_excess_paise,
                    "balance_principal_paise": loan.outstanding_principal_paise,
                },
            }
        finally:
            db.close()
