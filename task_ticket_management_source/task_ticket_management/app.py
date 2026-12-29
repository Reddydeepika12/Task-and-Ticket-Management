from datetime import datetime
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, flash, session, abort
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.config["SECRET_KEY"] = "change-this-secret-key-before-deployment"
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///task_ticket.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
db = SQLAlchemy(app)

ROLES = ["HR", "Admin", "Manager", "Team Lead", "Team Member"]
TASK_STATUSES = ["Assigned", "Opened", "In Progress", "Done", "Under Review", "Approved", "Rework"]
TICKET_STATUSES = ["Open", "Assigned", "In Progress", "Resolved", "Closed"]

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(30), nullable=False)
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class Project(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(160), nullable=False)
    description = db.Column(db.Text, default="")
    manager_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    team_lead_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    status = db.Column(db.String(30), default="Assigned")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    manager = db.relationship("User", foreign_keys=[manager_id])
    team_lead = db.relationship("User", foreign_keys=[team_lead_id])

class Task(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey("project.id"), nullable=False)
    title = db.Column(db.String(160), nullable=False)
    description = db.Column(db.Text, default="")
    assigned_to_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    status = db.Column(db.String(30), default="Assigned")
    due_date = db.Column(db.String(20), default="")
    remarks = db.Column(db.Text, default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    project = db.relationship("Project")
    assigned_to = db.relationship("User")

class Ticket(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    employee_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    project_id = db.Column(db.Integer, db.ForeignKey("project.id"), nullable=True)
    title = db.Column(db.String(160), nullable=False)
    description = db.Column(db.Text, nullable=False)
    priority = db.Column(db.String(20), default="Medium")
    status = db.Column(db.String(30), default="Open")
    assigned_to_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True)
    resolution = db.Column(db.Text, default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    employee = db.relationship("User", foreign_keys=[employee_id])
    assigned_to = db.relationship("User", foreign_keys=[assigned_to_id])
    project = db.relationship("Project")

def current_user():
    uid = session.get("user_id")
    return db.session.get(User, uid) if uid else None

@app.context_processor
def inject_user():
    return {"current_user": current_user()}

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not current_user():
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

def roles_required(*roles):
    def decorator(fn):
        @wraps(fn)
        @login_required
        def wrapper(*args, **kwargs):
            if current_user().role not in roles:
                abort(403)
            return fn(*args, **kwargs)
        return wrapper
    return decorator

def visible_projects(user):
    if user.role in ("Admin", "HR"):
        return Project.query.order_by(Project.created_at.desc()).all()
    if user.role == "Manager":
        return Project.query.filter_by(manager_id=user.id).all()
    if user.role == "Team Lead":
        return Project.query.filter_by(team_lead_id=user.id).all()
    task_project_ids = [t.project_id for t in Task.query.filter_by(assigned_to_id=user.id).all()]
    return Project.query.filter(Project.id.in_(task_project_ids)).all() if task_project_ids else []

def visible_tasks(user):
    if user.role in ("Admin", "HR"):
        return Task.query.order_by(Task.created_at.desc()).all()
    if user.role == "Manager":
        pids = [p.id for p in Project.query.filter_by(manager_id=user.id).all()]
        return Task.query.filter(Task.project_id.in_(pids)).all() if pids else []
    if user.role == "Team Lead":
        pids = [p.id for p in Project.query.filter_by(team_lead_id=user.id).all()]
        return Task.query.filter(Task.project_id.in_(pids)).all() if pids else []
    return Task.query.filter_by(assigned_to_id=user.id).all()

@app.route("/")
def index():
    return redirect(url_for("dashboard") if current_user() else url_for("login"))

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        user = User.query.filter_by(email=request.form["email"].strip().lower()).first()
        if user and user.check_password(request.form["password"]):
            session.clear()
            session["user_id"] = user.id
            return redirect(url_for("dashboard"))
        flash("Invalid email or password.", "error")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.route("/dashboard")
@login_required
def dashboard():
    user = current_user()
    projects = visible_projects(user)
    tasks = visible_tasks(user)
    if user.role in ("Admin", "HR", "Manager", "Team Lead"):
        tickets = Ticket.query.order_by(Ticket.created_at.desc()).all()
        if user.role == "Manager":
            pids = [p.id for p in Project.query.filter_by(manager_id=user.id).all()]
            tickets = Ticket.query.filter(Ticket.project_id.in_(pids)).all() if pids else []
        elif user.role == "Team Lead":
            pids = [p.id for p in Project.query.filter_by(team_lead_id=user.id).all()]
            tickets = Ticket.query.filter(Ticket.project_id.in_(pids)).all() if pids else []
    else:
        tickets = Ticket.query.filter_by(employee_id=user.id).all()
    return render_template("dashboard.html", projects=projects, tasks=tasks, tickets=tickets)

@app.route("/users", methods=["GET", "POST"])
@roles_required("Admin", "HR")
def users():
    if request.method == "POST":
        name = request.form["name"].strip()
        email = request.form["email"].strip().lower()
        role = request.form["role"]
        password = request.form["password"]
        if role not in ROLES or User.query.filter_by(email=email).first():
            flash("Invalid role or email already exists.", "error")
        elif len(password) < 8:
            flash("Password must contain at least 8 characters.", "error")
        else:
            u = User(name=name, email=email, role=role)
            u.set_password(password)
            db.session.add(u)
            db.session.commit()
            flash("User created.", "success")
        return redirect(url_for("users"))
    return render_template("users.html", users=User.query.order_by(User.name).all(), roles=ROLES)

@app.route("/projects", methods=["GET", "POST"])
@roles_required("Manager")
def projects():
    if request.method == "POST":
        lead = db.session.get(User, int(request.form["team_lead_id"]))
        if not lead or lead.role != "Team Lead":
            flash("Select a valid Team Lead.", "error")
        else:
            p = Project(name=request.form["name"].strip(),
                        description=request.form.get("description", "").strip(),
                        manager_id=current_user().id, team_lead_id=lead.id)
            db.session.add(p)
            db.session.commit()
            flash("Project assigned to Team Lead.", "success")
        return redirect(url_for("dashboard"))
    leads = User.query.filter_by(role="Team Lead").order_by(User.name).all()
    return render_template("projects.html", leads=leads)

@app.route("/tasks", methods=["GET", "POST"])
@login_required
def tasks():
    user = current_user()
    if request.method == "POST":
        if user.role != "Team Lead":
            abort(403)
        project = db.session.get(Project, int(request.form["project_id"]))
        member = db.session.get(User, int(request.form["assigned_to_id"]))
        if not project or project.team_lead_id != user.id or not member or member.role != "Team Member":
            abort(403)
        task = Task(project_id=project.id, title=request.form["title"].strip(),
                    description=request.form.get("description", "").strip(),
                    assigned_to_id=member.id, due_date=request.form.get("due_date", ""))
        db.session.add(task)
        db.session.commit()
        flash("Task assigned.", "success")
        return redirect(url_for("tasks"))
    return render_template("tasks.html", tasks=visible_tasks(user),
        projects=Project.query.filter_by(team_lead_id=user.id).all() if user.role == "Team Lead" else [],
        members=User.query.filter_by(role="Team Member").order_by(User.name).all() if user.role == "Team Lead" else [],
        statuses=TASK_STATUSES)

@app.route("/task/<int:task_id>/status", methods=["POST"])
@login_required
def update_task_status(task_id):
    task = db.session.get_or_404(Task, task_id)
    user = current_user()
    is_assignee = task.assigned_to_id == user.id
    is_lead = user.role == "Team Lead" and task.project.team_lead_id == user.id
    if not (is_assignee or is_lead):
        abort(403)
    new_status = request.form["status"]
    allowed = ["Opened", "In Progress", "Done", "Rework"] if is_assignee else ["Under Review", "Approved", "Rework"]
    if new_status not in allowed:
        abort(400)
    task.status = new_status
    task.remarks = request.form.get("remarks", "").strip()
    db.session.commit()
    flash("Task status updated.", "success")
    return redirect(url_for("tasks"))

@app.route("/project/<int:project_id>/submit", methods=["POST"])
@roles_required("Team Lead")
def submit_project(project_id):
    project = db.session.get_or_404(Project, project_id)
    if project.team_lead_id != current_user().id:
        abort(403)
    project_tasks = Task.query.filter_by(project_id=project.id).all()
    if not project_tasks or any(t.status != "Approved" for t in project_tasks):
        flash("All project tasks must be approved before final submission.", "error")
    else:
        project.status = "Submitted to Manager"
        db.session.commit()
        flash("Project submitted to Manager.", "success")
    return redirect(url_for("dashboard"))

@app.route("/project/<int:project_id>/approve", methods=["POST"])
@roles_required("Manager")
def approve_project(project_id):
    project = db.session.get_or_404(Project, project_id)
    if project.manager_id != current_user().id:
        abort(403)
    if project.status != "Submitted to Manager":
        abort(400)
    project.status = "Completed"
    db.session.commit()
    flash("Project approved and completed.", "success")
    return redirect(url_for("dashboard"))

@app.route("/tickets", methods=["GET", "POST"])
@login_required
def tickets():
    user = current_user()
    if request.method == "POST":
        project_id = request.form.get("project_id") or None
        ticket = Ticket(employee_id=user.id, project_id=int(project_id) if project_id else None,
                        title=request.form["title"].strip(),
                        description=request.form["description"].strip(),
                        priority=request.form.get("priority", "Medium"))
        db.session.add(ticket)
        db.session.commit()
        flash(f"Ticket TKT-{ticket.id} created.", "success")
        return redirect(url_for("tickets"))
    if user.role in ("Admin", "HR"):
        rows = Ticket.query.order_by(Ticket.created_at.desc()).all()
    elif user.role == "Manager":
        pids = [p.id for p in Project.query.filter_by(manager_id=user.id).all()]
        rows = Ticket.query.filter(Ticket.project_id.in_(pids)).order_by(Ticket.created_at.desc()).all() if pids else []
    elif user.role == "Team Lead":
        pids = [p.id for p in Project.query.filter_by(team_lead_id=user.id).all()]
        rows = Ticket.query.filter(Ticket.project_id.in_(pids)).order_by(Ticket.created_at.desc()).all() if pids else []
    else:
        rows = Ticket.query.filter_by(employee_id=user.id).order_by(Ticket.created_at.desc()).all()
    return render_template("tickets.html", tickets=rows, projects=visible_projects(user),
                           statuses=TICKET_STATUSES,
                           support_users=User.query.filter(User.role.in_(["Admin","HR","Manager","Team Lead"])).all())

@app.route("/ticket/<int:ticket_id>/update", methods=["POST"])
@roles_required("Admin", "HR", "Manager", "Team Lead")
def update_ticket(ticket_id):
    ticket = db.session.get_or_404(Ticket, ticket_id)
    user = current_user()
    if user.role == "Manager" and (not ticket.project or ticket.project.manager_id != user.id):
        abort(403)
    if user.role == "Team Lead" and (not ticket.project or ticket.project.team_lead_id != user.id):
        abort(403)
    status = request.form["status"]
    if status not in TICKET_STATUSES:
        abort(400)
    ticket.status = status
    ticket.resolution = request.form.get("resolution", "").strip()
    assignee = request.form.get("assigned_to_id")
    ticket.assigned_to_id = int(assignee) if assignee else None
    db.session.commit()
    flash("Ticket updated.", "success")
    return redirect(url_for("tickets"))

@app.errorhandler(403)
def forbidden(_):
    return "You do not have permission to access this page.", 403

def seed_demo_data():
    if User.query.count():
        return
    demo = [
        ("System Admin", "admin@example.com", "Admin"),
        ("HR User", "hr@example.com", "HR"),
        ("Project Manager", "manager@example.com", "Manager"),
        ("Team Lead", "lead@example.com", "Team Lead"),
        ("Team Member", "member@example.com", "Team Member"),
    ]
    for name, email, role in demo:
        u = User(name=name, email=email, role=role)
        u.set_password("Welcome123!")
        db.session.add(u)
    db.session.commit()

with app.app_context():
    db.create_all()
    seed_demo_data()

if __name__ == "__main__":
    app.run(debug=True)
