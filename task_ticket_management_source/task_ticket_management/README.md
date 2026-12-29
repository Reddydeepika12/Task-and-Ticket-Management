# Task and Ticket Management System

## Requirements
- Python 3.9+
- Flask
- Flask-SQLAlchemy

## Run
1. Extract this folder.
2. Open a terminal in the project folder.
3. Install dependencies:

   `pip install flask flask-sqlalchemy werkzeug`

4. Start the app:

   `python app.py`

5. Open `http://127.0.0.1:5000`

## Demo accounts
All demo accounts use password `Welcome123!`

- Admin: `admin@example.com`
- HR: `hr@example.com`
- Manager: `manager@example.com`
- Team Lead: `lead@example.com`
- Team Member: `member@example.com`

## Main workflow
1. Admin/HR creates user accounts.
2. Manager creates a project and assigns a Team Lead.
3. Team Lead creates tasks for Team Members.
4. Team Members update tasks to Opened, In Progress, Done, or Rework.
5. Team Lead reviews tasks and marks them Approved or Rework.
6. Team Lead submits the project after all tasks are approved.
7. Manager approves the submitted project.
8. Employees raise tickets; authorized roles update assignment, status, and resolution.

## Important notes
- This is a starter/demo application, not production-ready.
- Change `SECRET_KEY`, use a production database, enable HTTPS, add CSRF protection, input validation, audit logs, backups, and proper deployment settings before real company use.
- Email assignment notifications are not connected yet. Add SMTP or an email provider and send notifications after task creation.
- HR and Admin can create users; the sample HR role is intentionally granted the same user-administration access for demonstration.
