from flask import Blueprint, request, jsonify
from datetime import datetime
from app.extensions import db
from app.models import Note
from app.utils.decorators import login_required
from app.utils.helpers import uid

notes_bp = Blueprint("notes", __name__)

@notes_bp.route("/api/notes", methods=["GET"])
@login_required
def get_notes():
    u   = uid()
    cat = request.args.get("category","all")
    q   = Note.query.filter_by(user_id=u)
    if cat != "all": q = q.filter_by(category=cat)
    notes = q.order_by(Note.pinned.desc(), Note.updated_at.desc()).all()
    return jsonify([{"id":n.id,"title":n.title,"content":n.content,"category":n.category,
                     "color":n.color,"pinned":n.pinned,
                     "updated_at":n.updated_at.strftime("%Y-%m-%d")} for n in notes])

@notes_bp.route("/api/notes", methods=["POST"])
@login_required
def create_note():
    d = request.get_json() or {}
    if not d.get("title","").strip(): return jsonify({"error": "Title required"}), 400
    note = Note(user_id=uid(), title=d["title"].strip(), content=d.get("content",""),
                category=d.get("category","general"), color=d.get("color","#3B82F6"),
                pinned=d.get("pinned",False))
    db.session.add(note)
    db.session.commit()
    return jsonify({"message": "Note saved", "id": note.id}), 201

@notes_bp.route("/api/notes/<int:nid>", methods=["PUT"])
@login_required
def update_note(nid):
    note = Note.query.filter_by(id=nid, user_id=uid()).first()
    if not note: return jsonify({"error": "Not found"}), 404
    d = request.get_json() or {}
    for field in ["title","content","category","color","pinned"]:
        if field in d: setattr(note, field, d[field])
    note.updated_at = datetime.utcnow()
    db.session.commit()
    return jsonify({"message": "Note updated"})

@notes_bp.route("/api/notes/<int:nid>", methods=["DELETE"])
@login_required
def delete_note(nid):
    note = Note.query.filter_by(id=nid, user_id=uid()).first()
    if not note: return jsonify({"error": "Not found"}), 404
    db.session.delete(note)
    db.session.commit()
    return jsonify({"message": "Note deleted"})
