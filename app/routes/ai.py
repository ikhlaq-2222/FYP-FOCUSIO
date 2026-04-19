from flask import Blueprint, request, jsonify
from app.extensions import db
from app.models import User, Task, Note, AILog, ChatMessage
from app.utils.decorators import login_required
from app.utils.helpers import uid
from app.utils.ai_helpers import hf_chat, hf_summarize, openai_chat, smart_demo_chat, smart_prioritize, smart_tips
from config import Config

ai_bp = Blueprint("ai", __name__)

@ai_bp.route("/api/chat/history")
@login_required
def chat_history():
    msgs = ChatMessage.query.filter_by(user_id=uid()).order_by(ChatMessage.created_at.asc()).limit(50).all()
    return jsonify([{"id":m.id,"role":m.role,"message":m.message,
                     "created_at":m.created_at.strftime("%H:%M")} for m in msgs])

@ai_bp.route("/api/chat", methods=["POST"])
@login_required
def chat():
    d   = request.get_json() or {}
    msg = d.get("message","").strip()
    if not msg: return jsonify({"error": "Message required"}), 400
    u = uid()
    user = User.query.get(u)
    db.session.add(ChatMessage(user_id=u, role="user", message=msg))

    tasks = Task.query.filter_by(user_id=u).all()
    notes = Note.query.filter_by(user_id=u).order_by(Note.updated_at.desc()).limit(10).all()

    tasks_count = len(tasks)
    notes_count = Note.query.filter_by(user_id=u).count()
    pending     = sum(1 for t in tasks if t.status == "pending")

    # Build backend dataset context
    tasks_data = "\n".join([f"- {t.title} (Status: {t.status}, Priority: {t.priority}, Due: {t.due_date or 'None'})" for t in tasks])
    notes_data = "\n".join([f"- {n.title} (Category: {n.category})" for n in notes])

    response = None
    provider = "built-in"

    sys_msg = (f"You are Focusio AI, a helpful productivity assistant for {user.username}.\n"
               f"Their stats: {tasks_count} tasks ({pending} pending), {notes_count} notes.\n"
               f"Current tasks:\n{tasks_data or 'No tasks.'}\n\n"
               f"Recent notes:\n{notes_data or 'No notes.'}\n\n"
               "Use this specific backend dataset to accurately answer questions about their tasks and notes. "
               "Be concise, helpful, and use markdown formatting.")

    if Config.OPENAI_API_KEY:
        history = ChatMessage.query.filter_by(user_id=u).order_by(ChatMessage.created_at.desc()).limit(8).all()
        history.reverse()
        messages = [{"role":"system","content":sys_msg}]
        for h in history: messages.append({"role":h.role,"content":h.message})
        messages.append({"role":"user","content":msg})
        response = openai_chat(messages)
        if response: provider = "openai"

    if not response and Config.HF_API_KEY:
        response = hf_chat(msg, sys_msg)
        if response: provider = "huggingface"

    if not response:
        task_dicts = [{"title": t.title, "due_date": t.due_date, "priority": t.priority, "status": t.status} for t in tasks]
        note_dicts = [{"title": n.title, "category": n.category} for n in notes]
        response = smart_demo_chat(msg, username=user.username, tasks=task_dicts, notes=note_dicts, tasks_count=tasks_count, notes_count=notes_count)

    db.session.add(ChatMessage(user_id=u, role="assistant", message=response))
    db.session.add(AILog(user_id=u, feature="chatbot", prompt=msg[:100], response=response[:200], provider=provider))
    db.session.commit()
    return jsonify({"response": response, "provider": provider})

@ai_bp.route("/api/chat/clear", methods=["DELETE"])
@login_required
def clear_chat():
    ChatMessage.query.filter_by(user_id=uid()).delete()
    db.session.commit()
    return jsonify({"message": "Cleared"})

@ai_bp.route("/api/ai/prioritize", methods=["POST"])
@login_required
def ai_prioritize():
    u     = uid()
    tasks = Task.query.filter_by(user_id=u, status="pending").all()
    if not tasks: return jsonify({"error": "No pending tasks to analyse"}), 400

    task_list = "\n".join([f"- [{t.priority.upper()}] {t.title} (Due: {t.due_date or 'No deadline'})" for t in tasks])
    prompt    = f"Pending tasks:\n{task_list}\n\nSuggest best order with brief reasoning and a productivity tip."

    response, provider = None, "built-in"
    if Config.OPENAI_API_KEY:
        r = openai_chat([{"role":"system","content":"You are a productivity coach. Use markdown."},
                         {"role":"user","content":prompt}])
        if r: response, provider = r, "openai"
    if not response and Config.HF_API_KEY:
        r = hf_chat(prompt, "You are a productivity coach. Be concise, use markdown.")
        if r: response, provider = r, "huggingface"
    if not response:
        response = smart_prioritize(tasks)

    db.session.add(AILog(user_id=u, feature="prioritize", prompt=f"{len(tasks)} tasks",
                         response=response[:300], provider=provider))
    db.session.commit()
    return jsonify({"response": response, "provider": provider})

@ai_bp.route("/api/ai/summarize", methods=["POST"])
@login_required
def ai_summarize():
    u      = uid()
    nid    = (request.get_json() or {}).get("note_id")
    note   = Note.query.filter_by(id=nid, user_id=u).first()
    if not note: return jsonify({"error": "Note not found"}), 404
    if len(note.content.strip()) < 20:
        return jsonify({"error": "Note is too short to summarise (minimum 20 characters)"}), 400

    response, provider = None, "built-in"
    if Config.HF_API_KEY:
        r = hf_summarize(note.content)
        if r:
            response = f"**📄 AI Summary (BART):**\n\n{r}\n\n---\n*Powered by facebook/bart-large-cnn*"
            provider = "huggingface"
    if not response and Config.OPENAI_API_KEY:
        r = openai_chat([{"role":"system","content":"Summarise the note. Output: 2-sentence summary, key points (bullets), action items (if any). Use markdown."},
                          {"role":"user","content":f"Note: '{note.title}'\n\n{note.content}"}])
        if r: response, provider = r, "openai"
    if not response:
        words = note.content.split()
        preview = " ".join(words[:50]) + ("..." if len(words) > 50 else "")
        response = (f"**📄 Note Summary: {note.title}**\n\n"
                    f"**Content Overview:**\n{preview}\n\n"
                    f"**Key Stats:** {len(words)} words · Category: {note.category}\n\n"
                    f"*Set HF_API_KEY for real AI summarisation*")

    db.session.add(AILog(user_id=u, feature="summarize", prompt=f"Note: {note.title}",
                         response=response[:300], provider=provider))
    db.session.commit()
    return jsonify({"response": response, "provider": provider})

@ai_bp.route("/api/ai/tips", methods=["POST"])
@login_required
def ai_tips():
    u     = uid()
    total = Task.query.filter_by(user_id=u).count()
    done  = Task.query.filter_by(user_id=u, status="completed").count()
    rate  = round((done/total*100) if total else 0)
    notes = Note.query.filter_by(user_id=u).count()

    prompt = (f"My stats: {total} tasks, {done} completed ({rate}% rate), {notes} notes. "
              "Give personalised productivity coaching with specific actionable advice.")

    response, provider = None, "built-in"
    if Config.OPENAI_API_KEY:
        r = openai_chat([{"role":"system","content":"You are an encouraging productivity coach. Use markdown with emojis."},
                          {"role":"user","content":prompt}])
        if r: response, provider = r, "openai"
    if not response and Config.HF_API_KEY:
        r = hf_chat(prompt, "You are a supportive productivity coach. Use markdown.")
        if r: response, provider = r, "huggingface"
    if not response:
        response = smart_tips(total, done, rate, notes)

    db.session.add(AILog(user_id=u, feature="tips", prompt=f"Rate:{rate}%",
                         response=response[:300], provider=provider))
    db.session.commit()
    return jsonify({"response": response, "provider": provider})

@ai_bp.route("/api/ai/provider-status")
@login_required
def ai_status():
    return jsonify({
        "openai": bool(Config.OPENAI_API_KEY),
        "huggingface": bool(Config.HF_API_KEY),
        "active_provider": "openai" if Config.OPENAI_API_KEY else "huggingface" if Config.HF_API_KEY else "built-in"
    })
