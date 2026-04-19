# Focusio - AI-Powered Productivity System

Focusio is a comprehensive productivity management system designed for final year projects (FYP) and general usage. It combines task management, note-taking, and file storage with intelligent AI integrations.

## Features
- **Task Management**: Create, assign, and track tasks with priorities and deadlines.
- **Smart Notes**: Take notes and get AI summaries.
- **File Storage**: Upload and manage project files.
- **AI Integrations**: Built-in HuggingFace and OpenAI support for productivity tips and task prioritization.
- **Modular Architecture**: Professional Flask structure utilizing blueprints and Jinja2 templating.
- **Admin Dashboard**: Generate PDF/CSV reports and monitor user activity.

## Setup Instructions

1. **Install Dependencies**
   ```bash
   pip install -r requirements.txt
   ```

2. **Environment Variables**
   Rename `.env.example` to `.env` and fill in your keys:
   ```bash
   cp .env.example .env
   ```

3. **Run the Application**
   ```bash
   python run.py
   ```
   The server will start at `http://127.0.0.1:5000`.

## Default Admin Credentials
- **Username**: admin
- **Password**: Admin@2024!
