from flask import Blueprint, request, jsonify
from app.extensions import db
from app.models import Expense
from app.utils.decorators import login_required
from app.utils.helpers import uid
from datetime import datetime

finance_bp = Blueprint("finance", __name__)

@finance_bp.route("/api/finance", methods=["GET"])
@login_required
def get_expenses():
    expenses = Expense.query.filter_by(user_id=uid()).order_by(Expense.date.desc()).all()
    return jsonify([{
        "id": e.id, "amount": e.amount, "description": e.description,
        "category": e.category, "date": e.date.strftime("%Y-%m-%d %H:%M")
    } for e in expenses])

@finance_bp.route("/api/finance", methods=["POST"])
@login_required
def add_expense():
    d = request.get_json()
    if not d or not d.get("amount") or not d.get("description"):
        return jsonify({"error": "Amount and description are required"}), 400
    
    try:
        amt = float(d["amount"])
    except ValueError:
        return jsonify({"error": "Invalid amount"}), 400

    e = Expense(
        user_id=uid(),
        amount=amt,
        description=d["description"][:200],
        category=d.get("category", "general")[:50]
    )
    db.session.add(e)
    db.session.commit()
    return jsonify({"message": "Expense added", "id": e.id}), 201

@finance_bp.route("/api/finance/<int:eid>", methods=["DELETE"])
@login_required
def delete_expense(eid):
    e = Expense.query.filter_by(id=eid, user_id=uid()).first()
    if not e:
        return jsonify({"error": "Not found"}), 404
    db.session.delete(e)
    db.session.commit()
    return jsonify({"message": "Expense deleted"})

@finance_bp.route("/api/budget", methods=["GET"])
@login_required
def get_budget():
    from app.models import Budget
    b = Budget.query.filter_by(user_id=uid()).first()
    return jsonify({"budget": b.amount if b else 0.0})

@finance_bp.route("/api/budget", methods=["POST"])
@login_required
def set_budget():
    from app.models import Budget
    d = request.get_json()
    try:
        amt = float(d.get("amount", 0))
    except (ValueError, TypeError):
        return jsonify({"error": "Invalid amount"}), 400
        
    b = Budget.query.filter_by(user_id=uid()).first()
    if not b:
        b = Budget(user_id=uid(), amount=amt)
        db.session.add(b)
    else:
        b.amount = amt
    db.session.commit()
    return jsonify({"message": "Budget updated", "budget": b.amount})
