"""
Category & Subcategory Management Service
Allows dynamic addition, editing, disabling, and fetching of expense categories.
"""
from typing import List, Optional, Tuple
from sqlalchemy import func
from database.connection import SessionLocal
from database.models import Category, Subcategory, FinancialTransaction, BudgetCategory, RecurringRule, AuditLog
from core.authentication import AuthService

class CategoryService:
    @staticmethod
    def get_all_categories(active_only: bool = True) -> List[Category]:
        db = SessionLocal()
        try:
            q = db.query(Category)
            if active_only:
                q = q.filter_by(is_active=True)
            return q.order_by(Category.name).all()
        finally:
            db.close()

    @staticmethod
    def get_categories_by_type(category_type: str = "Expense", active_only: bool = True) -> List[Category]:
        db = SessionLocal()
        try:
            q = db.query(Category)
            if active_only:
                q = q.filter_by(is_active=True)
            if category_type:
                q = q.filter(Category.category_type.ilike(category_type))
            cats = q.order_by(Category.name).all()
            if not cats and category_type == "Expense":
                # Fallback to all active categories if none specifically tagged
                return db.query(Category).filter_by(is_active=True).order_by(Category.name).all()
            return cats
        finally:
            db.close()

    @staticmethod
    def get_subcategories(category_id: int, active_only: bool = True) -> List[Subcategory]:
        db = SessionLocal()
        try:
            q = db.query(Subcategory).filter_by(category_id=category_id)
            if active_only:
                q = q.filter_by(is_active=True)
            return q.order_by(Subcategory.name).all()
        finally:
            db.close()

    @staticmethod
    def _emit_data_changed():
        try:
            from core.events import AppEvents
            AppEvents.data_changed.emit()
        except Exception:
            pass

    @staticmethod
    def create_category(
        name: str,
        color: str = "#38bdf8",
        icon: str = "folder",
        is_active: bool = True,
        category_type: str = "Expense"
    ) -> Tuple[bool, str, Optional[Category]]:
        if not AuthService.can_modify_transactions():
            return False, "Unauthorized action", None

        name = name.strip()
        if not name:
            return False, "Category name cannot be empty", None

        db = SessionLocal()
        try:
            existing = db.query(Category).filter(func.lower(Category.name) == name.lower()).first()
            if existing:
                if is_active and not existing.is_active:
                    existing.is_active = True
                    existing.name = name
                    db.commit()
                    CategoryService._emit_data_changed()
                db.expunge(existing)
                return True, "Category already exists", existing

            cat = Category(
                name=name,
                category_type=category_type,
                color=color,
                icon=icon,
                is_active=is_active
            )
            db.add(cat)
            db.commit()
            db.refresh(cat)
            db.expunge(cat)
            CategoryService._emit_data_changed()
            return True, "Category created successfully", cat
        except Exception as e:
            db.rollback()
            return False, str(e), None
        finally:
            db.close()

    @staticmethod
    def update_category(
        category_id: int,
        new_name: str,
        category_type: Optional[str] = None
    ) -> Tuple[bool, str, Optional[Category]]:
        if not AuthService.can_modify_transactions():
            return False, "Unauthorized action", None

        new_name = new_name.strip()
        if not new_name:
            return False, "Category name cannot be empty", None

        db = SessionLocal()
        try:
            cat = db.query(Category).filter_by(id=category_id).first()
            if not cat:
                return False, "Category not found", None

            dup = db.query(Category).filter(
                Category.id != category_id,
                func.lower(Category.name) == new_name.lower()
            ).first()
            if dup:
                return False, f"Category '{new_name}' already exists", None

            cat.name = new_name
            if category_type:
                cat.category_type = category_type
            db.commit()
            db.refresh(cat)
            db.expunge(cat)
            CategoryService._emit_data_changed()
            return True, "Category updated successfully", cat
        except Exception as e:
            db.rollback()
            return False, str(e), None
        finally:
            db.close()

    @staticmethod
    def delete_category(category_id: int) -> Tuple[bool, str]:
        if not AuthService.can_modify_transactions():
            return False, "Unauthorized action"

        db = SessionLocal()
        try:
            cat = db.query(Category).filter_by(id=category_id).first()
            if not cat:
                return False, "Category not found"

            has_txns = db.query(FinancialTransaction).filter_by(
                category_id=category_id, is_deleted=False
            ).first() is not None
            has_rules = db.query(RecurringRule).filter_by(category_id=category_id).first() is not None
            has_budgets = db.query(BudgetCategory).filter_by(category_id=category_id).first() is not None

            if has_txns or has_rules or has_budgets:
                cat.is_active = False
            else:
                db.delete(cat)

            db.commit()
            CategoryService._emit_data_changed()
            return True, "Category deleted successfully"
        except Exception as e:
            db.rollback()
            return False, str(e)
        finally:
            db.close()

    @staticmethod
    def add_subcategory(category_id: int, subcategory_name: str) -> Tuple[bool, str, Optional[Subcategory]]:
        if not AuthService.can_modify_transactions():
            return False, "Unauthorized action", None

        subcategory_name = subcategory_name.strip()
        if not subcategory_name:
            return False, "Subcategory name cannot be empty", None

        db = SessionLocal()
        try:
            existing = db.query(Subcategory).filter_by(category_id=category_id, name=subcategory_name).first()
            if existing:
                return False, f"Subcategory '{subcategory_name}' already exists in this category", None

            sub = Subcategory(category_id=category_id, name=subcategory_name, is_active=True)
            db.add(sub)
            db.commit()
            db.refresh(sub)
            db.expunge(sub)
            return True, "Subcategory added successfully", sub
        except Exception as e:
            db.rollback()
            return False, str(e), None
        finally:
            db.close()
