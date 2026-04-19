from flask import Blueprint, request, jsonify
from app.extensions import db
from app.models import Contact
from app.utils.decorators import login_required
from app.utils.helpers import uid

contacts_bp = Blueprint("contacts", __name__)

@contacts_bp.route("/api/contacts", methods=["GET"])
@login_required
def get_contacts():
    contacts = Contact.query.filter_by(user_id=uid()).order_by(Contact.name.asc()).all()
    return jsonify([{
        "id": c.id, "name": c.name, "relationship": c.relationship,
        "phone": c.phone, "email": c.email, "birthday": c.birthday,
        "notes": c.notes
    } for c in contacts])

@contacts_bp.route("/api/contacts", methods=["POST"])
@login_required
def create_contact():
    d = request.get_json()
    if not d or not d.get("name"):
        return jsonify({"error": "Name is required"}), 400
    
    c = Contact(
        user_id=uid(),
        name=d["name"][:100],
        relationship=d.get("relationship", "friend")[:50],
        phone=d.get("phone", "")[:50],
        email=d.get("email", "")[:150],
        birthday=d.get("birthday", "")[:20],
        notes=d.get("notes", "")
    )
    db.session.add(c)
    db.session.commit()
    return jsonify({"message": "Contact added", "id": c.id}), 201

@contacts_bp.route("/api/contacts/<int:cid>", methods=["PUT"])
@login_required
def update_contact(cid):
    c = Contact.query.filter_by(id=cid, user_id=uid()).first()
    if not c:
        return jsonify({"error": "Not found"}), 404
    
    d = request.get_json()
    if "name" in d and d["name"]: c.name = d["name"][:100]
    if "relationship" in d: c.relationship = d["relationship"][:50]
    if "phone" in d: c.phone = d["phone"][:50]
    if "email" in d: c.email = d["email"][:150]
    if "birthday" in d: c.birthday = d["birthday"][:20]
    if "notes" in d: c.notes = d["notes"]
    
    db.session.commit()
    return jsonify({"message": "Contact updated"})

@contacts_bp.route("/api/contacts/<int:cid>", methods=["DELETE"])
@login_required
def delete_contact(cid):
    c = Contact.query.filter_by(id=cid, user_id=uid()).first()
    if not c:
        return jsonify({"error": "Not found"}), 404
    db.session.delete(c)
    db.session.commit()
    return jsonify({"message": "Contact deleted"})
