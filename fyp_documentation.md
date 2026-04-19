# Final Year Project Documentation

## Title Page
**Project Title:** Intelligent Task Management System with AI Assistant, Secure Authentication, and Admin Analytics Dashboard (Focusio)  
**Degree:** Bachelor of Science in Computer Science (BSCS)  
**Submitted By:** [Your Name / Group Members]  
**Supervised By:** [Supervisor's Name]  
**Date:** [Submission Date]  

---

## 1. Abstract
The modern digital workspace is often fragmented, requiring users to constantly switch between disparate applications for task management, note-taking, and file storage. This fragmentation leads to reduced productivity, cognitive overload, and poor time management. This project presents Focusio, an Intelligent Task Management System designed to centralise and streamline the modern workflow. The system integrates a robust task management module with a native AI productivity assistant, highly secure authentication mechanisms (including OTP verification and Google OAuth), and a comprehensive Admin Analytics Dashboard. Built using a modern web stack (Python/Flask, JavaScript, HTML5/CSS3), Focusio bridges the gap between traditional to-do lists and advanced, AI-driven workflow optimization, ultimately enhancing user focus and efficiency.

---

## 2. Problem Statement
Students and professionals struggle with "app fatigue"—the necessity of using multiple, disconnected tools to manage their daily lives. Traditional task managers lack intelligent prioritization and often feature inadequate security measures. Furthermore, administrators of such platforms lack actionable insights into user engagement and system health. There is a pressing need for a unified platform that not only organizes tasks and files securely but also actively assists the user in prioritizing their workload using artificial intelligence, while providing administrators with real-time, data-driven analytics.

---

## 3. Objectives
The primary objectives of this project are:
1. To develop a centralized, intuitive platform for comprehensive task and note management.
2. To implement a highly secure, multi-layered authentication system including OTP verification and OAuth.
3. To integrate an Artificial Intelligence assistant capable of natural language processing to provide productivity tips, deadline reminders, and task summarization.
4. To build an Administrative Dashboard that offers detailed data visualization, user management, and automated PDF report generation.
5. To ensure data integrity, responsive design, and robust error handling across the entire application architecture.

---

## 4. System Overview
Focusio is a cloud-based Software-as-a-Service (SaaS) application operating on a client-server architecture. The frontend provides a responsive, single-page application (SPA) experience using vanilla JavaScript and CSS, ensuring low latency and high accessibility. The backend is powered by Python and the Flask framework, handling REST API requests, database ORM operations (SQLAlchemy), and secure session management. The system intelligently routes user queries to external NLP APIs (OpenAI / HuggingFace) or a robust built-in AI engine depending on API availability.

---

## 5. Modules Description

### 5.1 User Module
- **Registration & Profile Management:** Users can register accounts, update profiles, and manage personal data.
- **Task Management Engine:** Allows users to Create, Read, Update, and Delete (CRUD) tasks. Tasks include attributes for priority, status, and deadlines.
- **Note & File Storage:** Users can write categorized notes and securely upload files directly into the workspace.
- **Personal CRM (Contacts & Network):** Allows users to save detailed information regarding their network (friends, family, colleagues) in a secure, private database.
- **Pomodoro Focus Timer:** A native 25-minute deep-work session timer featuring browser push notifications to encourage unbroken focus on pending tasks.
- **Live Local Calendar & WebCal Sync:** An embedded interactive FullCalendar.js grid mapping all deadlines visually, alongside a secure one-way WebCal feed URL to sync tasks to external apps like Google Calendar.
- **Personal Analytics Dashboard:** A real-time User Dashboard featuring a Chart.js Doughnut chart to visually map task completion ratios.
- **Expense & Budget Tracker:** A dedicated financial module allowing users to log personal or project-related expenses, categorized and visualized in real-time using a dynamic Chart.js Pie Chart.

### 5.2 Admin Module
- **User Governance:** Administrators can view all registered users, suspend accounts, and forcefully reset user passwords.
- **System Analytics:** Provides visual charts mapping user growth, task completion rates, and daily platform activity.
- **Reporting System:** Capable of generating downloadable, beautifully formatted PDF reports of system metrics.

### 5.3 Artificial Intelligence System
- **Context-Aware Chatbot:** The AI dynamically reads the user’s specific database records (pending tasks, recent notes) to answer specific questions (e.g., "What are my deadlines?").
- **Smart Prioritization:** Analyzes impending deadlines and task urgency to computationally suggest the best order of execution.

---

## 6. System Architecture
The application follows the Model-View-Controller (MVC) architectural pattern:
- **Model:** Defined using SQLAlchemy ORM. Represents database tables (Users, Tasks, Notes, Files, Logs) and handles data validation.
- **View:** HTML templates rendered dynamically, paired with a robust JavaScript API wrapper that asynchronously updates the DOM.
- **Controller:** Flask Blueprints (`auth.py`, `tasks.py`, `ai.py`, `admin.py`) act as the business logic layer, routing HTTP requests to appropriate database queries and returning JSON responses.

---

## 7. Database Design Overview
The relational database is optimized for quick retrieval and strict data integrity. Key entities include:
- **User Table:** Stores `username`, `email`, `password_hash`, `phone`, `is_active`, `is_admin`, and verification flags.
- **Task Table:** Linked via Foreign Key to the User table. Stores `title`, `description`, `status` (pending/completed), `priority`, and `due_date`.
- **Note Table:** Stores `title`, `content`, and `category`.
- **File Table:** Stores `filename`, `file_path`, and `file_size` with strict user-association.
- **OTP/Log Tables:** Transient tables for tracking verification codes and administrative actions.

---

## 8. Key Features Explanation
- **OTP Verification System:** Upon registration, users receive dynamic verification codes. Accounts remain inactive until successful validation, preventing spam registrations.
- **Google OAuth Login:** Implements Google Identity Services, allowing frictionless, secure one-click sign-in without handling raw user passwords.
- **Real-Time Analytics:** The Admin Dashboard utilizes Chart.js to render complex backend query aggregations into interactive line and pie charts.
- **Automated PDF Export:** Utilizes the ReportLab library to programmatically generate secure, offline administrative reports detailing system health.

---

## 9. Security Implementation
Security is integrated at every layer of the application:
- **Password Cryptography:** All passwords are mathematically hashed and salted using the `Werkzeug.security` library. Raw passwords are never stored.
- **Authentication Hardening:** The system includes patched vulnerability checks ensuring string-boolean bypasses are blocked during Google OAuth token validation.
- **Session Security:** Utilizes secure, HTTP-only cookies to manage user sessions, protecting against Cross-Site Scripting (XSS) attacks.
- **Input Sanitization:** User inputs are strictly validated on both the frontend and backend. Backend data passed to the PDF generator is explicitly escaped to prevent XML/HTML injection crashes.

---

## 10. Technologies Used
- **Backend Framework:** Python 3, Flask, Blueprint routing
- **Database:** SQLite (scalable to PostgreSQL), Flask-SQLAlchemy ORM
- **Frontend Core:** HTML5, Vanilla CSS3 (Custom Design System), JavaScript (ES6+ async/await)
- **Authentication:** Google Identity Services (OAuth 2.0), Flask-Session
- **Data Visualization & Reporting:** Chart.js, ReportLab (PDF)
- **Artificial Intelligence:** OpenAI API, HuggingFace Inference API, Regex-based NLP processing

---

## 11. Testing & Debugging
Rigorous testing was conducted to ensure system stability:
- **Authentication Flow Testing:** Simulated edge cases for expired OTPs and incorrect credentials. Successfully patched a critical bug where users were indefinitely locked out if they only verified their email and not their phone.
- **API Response Testing:** Used programmatic Python scripts to simulate concurrent network requests to the admin login and PDF generation routes, successfully uncovering and patching an HTML-escaping crash in the ReportLab engine.
- **UI/UX Testing:** Verified responsive design scaling across desktop and mobile views, ensuring interactive modals (e.g., Privacy Policy) overlay correctly.

---

## 12. Future Enhancements
While the current iteration fulfills all core objectives and exceeds initial scope boundaries, future development could include:
1. **Machine Learning Predictive Analytics:** Training custom models to predict exactly when a user will complete a task based on their past historical performance.
2. **Real-time Collaboration Workspace (WebSockets):** Implementing Flask-SocketIO to allow live chatting and instant task updating when multiple users are assigned to a collaborative task.
3. **End-to-End Encryption (E2EE):** Upgrading the Note database structure to support client-side AES-256 encryption before transmission, ensuring elite privacy.

---

## 13. Conclusion
The Intelligent Task Management System (Focusio) successfully solves the problem of digital workspace fragmentation. By fusing robust software engineering principles with modern artificial intelligence, the application proves that task management can be highly secure, deeply analytical, and proactively helpful. The rigorous implementation of OTP flows, OAuth, and a bespoke Admin Analytics dashboard successfully meets the high academic and technical standards required for a Computer Science Final Year Project.
