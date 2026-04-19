import json, urllib.request, random
from datetime import datetime
from config import Config

def hf_chat(prompt, system="You are a helpful assistant."):
    if not Config.HF_API_KEY: return None
    try:
        full_prompt = f"<|system|>\n{system}\n<|user|>\n{prompt}\n<|assistant|>\n"
        payload = json.dumps({
            "inputs": full_prompt,
            "parameters": {"max_new_tokens": 500, "temperature": 0.7, "return_full_text": False}
        }).encode()
        req = urllib.request.Request(
            "https://api-inference.huggingface.co/models/HuggingFaceH4/zephyr-7b-beta",
            data=payload,
            headers={"Content-Type": "application/json",
                     "Authorization": f"Bearer {Config.HF_API_KEY}"},
            method="POST"
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read())
        if isinstance(data, list) and data:
            txt = data[0].get("generated_text", "").strip()
            if "<|assistant|>" in txt:
                txt = txt.split("<|assistant|>")[-1].strip()
            return txt if len(txt) > 10 else None
    except Exception as e:
        print(f"HF error: {e}")
    return None

def hf_summarize(text):
    if not Config.HF_API_KEY: return None
    try:
        payload = json.dumps({
            "inputs": text[:1024],
            "parameters": {"max_length": 200, "min_length": 40, "do_sample": False}
        }).encode()
        req = urllib.request.Request(
            "https://api-inference.huggingface.co/models/facebook/bart-large-cnn",
            data=payload,
            headers={"Content-Type": "application/json",
                     "Authorization": f"Bearer {Config.HF_API_KEY}"},
            method="POST"
        )
        with urllib.request.urlopen(req, timeout=40) as resp:
            data = json.loads(resp.read())
        if isinstance(data, list) and data:
            return data[0].get("summary_text", "").strip()
    except Exception as e:
        print(f"HF summarize error: {e}")
    return None

def openai_chat(messages):
    if not Config.OPENAI_API_KEY: return None
    try:
        payload = json.dumps({
            "model": "gpt-3.5-turbo",
            "messages": messages,
            "max_tokens": 600,
            "temperature": 0.7
        }).encode()
        req = urllib.request.Request(
            "https://api.openai.com/v1/chat/completions",
            data=payload,
            headers={"Content-Type": "application/json",
                     "Authorization": f"Bearer {Config.OPENAI_API_KEY}"},
            method="POST"
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read())
        return data["choices"][0]["message"]["content"].strip()
    except Exception as e:
        print(f"OpenAI error: {e}")
    return None

def smart_demo_chat(msg, username="", tasks=None, notes=None, tasks_count=0, notes_count=0):
    m = msg.lower().strip()

    tasks = tasks or []
    notes = notes or []

    # Query: High priority tasks
    if any(w in m for w in ["high priority", "important task", "top priority"]):
        high_tasks = [t for t in tasks if t.get('priority') == 'high' and t.get('status') != 'completed']
        if not high_tasks: return "You don't have any pending high priority tasks at the moment! 🎉"
        res = "🔴 **Your High Priority Tasks:**\n"
        for t in high_tasks:
            res += f"- {t['title']} (Due: {t.get('due_date') or 'No deadline'})\n"
        return res

    # Query: Pending / Incomplete tasks
    if any(w in m for w in ["pending task", "incomplete", "what are my task", "list my task"]):
        pending = [t for t in tasks if t.get('status') == 'pending']
        if not pending: return "You don't have any pending tasks right now. Great job! 🚀"
        res = f"🕒 **You have {len(pending)} pending tasks:**\n"
        for t in pending[:5]: # Show top 5
            res += f"- {t['title']} [{t.get('priority').upper()}]\n"
        if len(pending) > 5: res += f"\n*...and {len(pending)-5} more.*"
        return res

    # Query: Completed tasks
    if any(w in m for w in ["completed task", "finished task", "done task"]):
        done = [t for t in tasks if t.get('status') == 'completed']
        if not done: return "You haven't completed any tasks yet. Time to get to work! 💪"
        res = f"✅ **You have completed {len(done)} tasks:**\n"
        for t in done[:5]:
            res += f"- ~{t['title']}~\n"
        return res

    # Query: Notes / Latest Note
    if any(w in m for w in ["note", "latest note", "recent note"]):
        if not notes: return "You haven't created any notes yet. 📝"
        res = f"📝 **Your Recent Notes:**\n"
        for n in notes[:3]:
            res += f"- {n['title']} (Category: {n.get('category')})\n"
        return res

    # Query: Task count
    if any(w in m for w in ["how many task", "task count"]):
        return f"You currently have **{tasks_count} tasks** in your workspace."

    # Query: Creation help
    if any(w in m for w in ["create task", "add task", "new task"]):
        return ("To create a new task:\n\n"
                "1. Click **Tasks** in the sidebar\n"
                "2. Click **+ New Task**\n"
                "3. Fill in title, description, priority, status, due date\n"
                "4. Click **Save Task**")

    # Query: Deadlines
    if any(w in m for w in ["deadline", "due", "reminder"]):
        if not tasks: return "No tasks found."
        today = datetime.today().date()
        overdue, due_today, due_soon = [], [], []
        for t in tasks:
            if not t.get("due_date") or t.get("status") == "completed": continue
            try: due = datetime.strptime(t["due_date"], "%Y-%m-%d").date()
            except: continue
            diff = (due - today).days
            if diff < 0: overdue.append(f"🔴 {t['title']} — Overdue ({t['due_date']})")
            elif diff == 0: due_today.append(f"🟠 {t['title']} — Due Today")
            elif diff <= 2: due_soon.append(f"🟡 {t['title']} — Due Soon ({t['due_date']})")
        response = []
        if overdue: response.append("🔴 OVERDUE TASKS:\n" + "\n".join(overdue))
        if due_today: response.append("🟠 DUE TODAY:\n" + "\n".join(due_today))
        if due_soon: response.append("🟡 DUE SOON (next 2 days):\n" + "\n".join(due_soon))
        if not response: return "✅ No urgent tasks. Everything is under control!"
        return "\n\n".join(response)

    # Query: Productivity tips
    if any(w in m for w in ["productivity", "focus", "time management", "tip", "advice"]):
        return ("**💡 Top Productivity Tips:**\n"
                "1. **Eat the Frog** — Tackle your hardest task first thing in the morning.\n"
                "2. **Pomodoro Technique** — Work for 25 mins, then take a 5 min break.\n"
                "3. **Time Blocking** — Schedule specific tasks in calendar blocks.\n"
                "4. **Two-Minute Rule** — If it takes less than two minutes, do it now.")

    if any(w in m for w in ["help", "features", "what can you do"]):
        return ("**I am integrated directly with your workspace! Ask me things like:**\n"
                "- *'What are my high priority tasks?'*\n"
                "- *'What deadlines do I have?'*\n"
                "- *'Show me my pending tasks'* \n"
                "- *'What are my recent notes?'*")

    # FYP Presentation Queries
    if any(w in m for w in ["fyp how helpful", "how helpful is this fyp", "how is this fyp helpful", "fyp helpful"]):
        return ("**🎓 Focusio as a Final Year Project:**\n\n"
                "Focusio demonstrates a comprehensive integration of modern web technologies, AI, and productivity methodologies. "
                "It solves real-world workflow fragmentation by combining task management, note-taking, and intelligent AI assistance into a single, cohesive platform. "
                "It showcases advanced technical skills including real-time OAuth, complex database management, automated PDF report generation, and dynamic AI API integrations.")

    if any(w in m for w in ["student how helpful", "helpful for student", "help student", "good for student"]):
        return ("**🎒 How Focusio Helps Students:**\n\n"
                "Students face unique challenges balancing multiple assignments, lectures, and personal projects. Focusio helps by:\n"
                "1. **Centralising Work:** Keeping lecture notes and assignment tasks in one unified workspace.\n"
                "2. **AI Prioritisation:** The system automatically suggests which assignment to tackle first based on upcoming deadlines.\n"
                "3. **Time Management:** Built-in productivity tips and deadline tracking help reduce procrastination during stressful exam seasons.")

    if any(w in m for w in ["why choose this project", "why this project", "reason for this project", "uni project"]):
        return ("**🎯 Why Choose Focusio for a University Project?**\n\n"
                "This project was chosen because it perfectly bridges theoretical computer science with practical software engineering. It requires mastering:\n"
                "- **Full-Stack Architecture:** Connecting a responsive frontend with a robust Python/Flask backend.\n"
                "- **Artificial Intelligence:** Implementing natural language processing for intelligent chatbot interactions.\n"
                "- **Security & Auth:** Building a highly secure system with OTP verification and Google OAuth.\n\n"
                "It is a highly scalable SaaS application that solves a genuine, widespread problem: digital clutter and distraction.")

    if any(w in m for w in ["thank", "thanks"]):
        return "You're very welcome! 😊 Let me know if you need anything else."

    import re
    greetings = ["hello","hi","hey","greetings","good morning","good afternoon","good evening","helo","hii","hy"]
    if any(re.search(r'\b' + g + r'\b', m) for g in greetings):
        return (f"Hello {username}! 👋 I'm **Focusio AI**, your intelligent productivity assistant.\n\n"
                f"You currently have **{tasks_count} tasks** and **{notes_count} notes**.\n\n"
                "I can help you with:\n"
                "- 📋 Tracking high priority or pending tasks\n"
                "- 📝 Finding your recent notes\n"
                "- ⏰ Deadline tracking & reminders\n"
                "- 💡 Productivity tips & strategies\n\n"
                "What would you like to know about your workspace?")

    # Fallback default response that actually uses the dataset
    fallback = "I'm your Focusio AI! I am directly connected to your workspace.\n\n"
    if tasks_count > 0: fallback += f"I see you have **{tasks_count} tasks**. "
    if notes_count > 0: fallback += f"I also see you have **{notes_count} notes**. "
    fallback += "\n\nTry asking me: *'What are my high priority tasks?'* or *'Show my deadlines'*."
    return fallback

def smart_prioritize(tasks):
    if not tasks: return "No pending tasks to analyse!"
    today = datetime.utcnow().date()
    scored = []
    for t in tasks:
        score = 0
        if t.priority == "high": score += 30
        elif t.priority == "medium": score += 15
        if t.due_date:
            try:
                due = datetime.strptime(t.due_date, "%Y-%m-%d").date()
                days_left = (due - today).days
                if days_left < 0: score += 50
                elif days_left == 0: score += 40
                elif days_left <= 2: score += 30
                elif days_left <= 7: score += 15
                else: score += 5
            except: pass
        scored.append((score, t))
    scored.sort(key=lambda x: x[0], reverse=True)
    result = "## 🎯 AI Task Prioritisation Report\n\n"
    result += f"*Analysed {len(tasks)} pending tasks*\n\n### Recommended Order:\n\n"
    for i, (score, t) in enumerate(scored, 1):
        urgency = "🔴 Critical" if score >= 50 else "🟡 Important" if score >= 25 else "🟢 Normal"
        due_str = f" · Due: {t.due_date}" if t.due_date else ""
        result += f"{i}. **{t.title}** ({urgency})\n   Priority: {t.priority.upper()}{due_str}\n\n"
    return result

def smart_tips(total, done, rate, notes_count):
    result = "## 💡 Personalised Productivity Analysis\n\n"
    result += f"**{total}** total tasks · **{done}** completed · **{rate}%** rate · **{notes_count}** notes\n\n"
    if rate >= 80:
        result += "### 🏆 Excellent Performance!\n- Raise the bar with ambitious goals\n- Mentor teammates\n- Schedule deep work blocks"
    elif rate >= 50:
        result += "### 📈 Good Progress!\n- Morning planning: top 3 priorities\n- Limit WIP to 3 tasks\n- Weekly review every Sunday"
    else:
        result += "### 🚀 Let's Boost Productivity!\n- Start small: ONE task today\n- Break large tasks into 30-min chunks\n- Give every task a due date"
    return result
