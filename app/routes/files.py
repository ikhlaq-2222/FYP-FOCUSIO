import os, uuid
from flask import Blueprint, request, jsonify, current_app, send_from_directory
from werkzeug.utils import secure_filename
from app.extensions import db
from app.models import File
from app.utils.decorators import login_required
from app.utils.helpers import uid, notify, allowed_file

files_bp = Blueprint("files", __name__)

@files_bp.route("/api/files")
@login_required
def get_files():
    files = File.query.filter_by(user_id=uid()).order_by(File.uploaded_at.desc()).all()
    return jsonify([{
        "id":f.id,"original_name":f.original_name,"file_type":f.file_type,
        "file_size": f"{round(f.file_size/1024,1)} KB" if f.file_size<1048576 else f"{round(f.file_size/1048576,1)} MB",
        "uploaded_at":f.uploaded_at.strftime("%Y-%m-%d %H:%M")
    } for f in files])

@files_bp.route("/api/files/upload", methods=["POST"])
@login_required
def upload_file():
    if "file" not in request.files: return jsonify({"error": "No file selected"}), 400
    f = request.files["file"]
    if not f.filename or not allowed_file(f.filename):
        return jsonify({"error": "Invalid file type"}), 400
    ext    = secure_filename(f.filename).rsplit(".",1)[1].lower()
    orig   = secure_filename(f.filename)
    fname  = f"{uuid.uuid4().hex}.{ext}"
    path   = os.path.join(current_app.config["UPLOAD_FOLDER"], fname)
    f.save(path)
    size   = os.path.getsize(path)
    rec    = File(user_id=uid(), filename=fname, original_name=orig, file_size=size, file_type=ext)
    db.session.add(rec)
    db.session.commit()
    notify(uid(), "File Uploaded 📁", f"'{orig}' was uploaded.", "info")
    return jsonify({"message": "Uploaded", "id": rec.id}), 201

@files_bp.route("/api/files/<int:fid>/download")
@login_required
def download_file(fid):
    rec = File.query.filter_by(id=fid, user_id=uid()).first()
    if not rec: return jsonify({"error": "Not found"}), 404
    return send_from_directory(current_app.config["UPLOAD_FOLDER"], rec.filename,
                               as_attachment=True, download_name=rec.original_name)

@files_bp.route("/api/files/<int:fid>", methods=["DELETE"])
@login_required
def delete_file(fid):
    rec = File.query.filter_by(id=fid, user_id=uid()).first()
    if not rec: return jsonify({"error": "Not found"}), 404
    path = os.path.join(current_app.config["UPLOAD_FOLDER"], rec.filename)
    if os.path.exists(path):
        try: os.remove(path)
        except: pass
    db.session.delete(rec)
    db.session.commit()
    return jsonify({"message": "Deleted"})
