import os, json, uuid, csv, io
from datetime import datetime, date, timedelta
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, flash, send_file, abort, jsonify
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from werkzeug.utils import secure_filename
from dotenv import load_dotenv
from config import Config
from models import db, User, Contract, Obligation, Notification, ActivityLog, Analysis
from ai_engine import extract_text_from_file, analyze_contract

load_dotenv()
app = Flask(__name__)
@app.context_processor
def inject_globals(): return {"now_date": date.today().strftime("%d %b %Y")}
app.config.from_object(Config)
os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
db.init_app(app)
login_manager = LoginManager(app)
login_manager.login_view = "login"

@login_manager.user_loader
def load_user(user_id): return db.session.get(User, int(user_id))

def log_action(action):
    db.session.add(ActivityLog(user_id=current_user.id, action=action))

def owned_contract(contract_id):
    contract = Contract.query.filter_by(id=contract_id, user_id=current_user.id).first()
    if not contract: abort(404)
    return contract

@app.errorhandler(413)
def too_large(_): 
    flash("File is too large. Maximum upload size is 16 MB.", "danger")
    return redirect(url_for("upload_contract"))

@app.route("/")
def home():
    if current_user.is_authenticated: return redirect(url_for("dashboard"))
    return render_template("landing.html")

@app.route("/register", methods=["GET","POST"])
def register():
    if request.method == "POST":
        name=request.form.get("name","").strip(); email=request.form.get("email","").strip().lower()
        password=request.form.get("password","")
        if not name or not email or len(password)<8:
            flash("Enter all details. Password must be at least 8 characters.", "danger")
        elif User.query.filter_by(email=email).first():
            flash("An account with this email already exists.", "danger")
        else:
            user=User(name=name,email=email); user.set_password(password); db.session.add(user); db.session.commit()
            login_user(user); flash("Welcome! Your account is ready.", "success"); return redirect(url_for("dashboard"))
    return render_template("auth.html", mode="register")

@app.route("/login", methods=["GET","POST"])
def login():
    if request.method=="POST":
        user=User.query.filter_by(email=request.form.get("email","").strip().lower()).first()
        if user and user.check_password(request.form.get("password","")):
            login_user(user); return redirect(url_for("dashboard"))
        flash("Invalid email or password.", "danger")
    return render_template("auth.html", mode="login")

@app.route("/logout")
@login_required
def logout():
    logout_user(); flash("You have been logged out.", "info"); return redirect(url_for("home"))

@app.route("/dashboard")
@login_required
def dashboard():
    contracts=Contract.query.filter_by(user_id=current_user.id).all()
    ids=[c.id for c in contracts]
    obligations=Obligation.query.join(Contract).filter(Contract.user_id==current_user.id).all()
    today=date.today()
    upcoming=sorted([o for o in obligations if o.due_date and o.due_date>=today and o.status!="Completed"],key=lambda x:x.due_date)[:6]
    stats={"total":len(contracts),"active":sum(c.status=="Active" for c in contracts),
           "pending":sum(o.status=="Pending" for o in obligations),
           "overdue":sum(o.status!="Completed" and o.due_date and o.due_date<today for o in obligations),
           "completed":sum(o.status=="Completed" for o in obligations)}
    recent=ActivityLog.query.filter_by(user_id=current_user.id).order_by(ActivityLog.created_at.desc()).limit(7).all()
    return render_template("dashboard.html",stats=stats,upcoming=upcoming,recent=recent)

@app.route("/contracts")
@login_required
def contracts():
    q=request.args.get("q","").strip()
    query=Contract.query.filter_by(user_id=current_user.id)
    if q: query=query.filter(Contract.title.ilike(f"%{q}%") | Contract.counterparty.ilike(f"%{q}%"))
    items=query.order_by(Contract.created_at.desc()).all()
    return render_template("contracts.html",contracts=items,q=q)

@app.route("/contracts/upload",methods=["GET","POST"])
@login_required
def upload_contract():
    if request.method=="POST":
        file=request.files.get("document")
        title=request.form.get("title","").strip()
        counterparty=request.form.get("counterparty","").strip()
        if not file or not file.filename:
            flash("Choose a PDF or DOCX document.", "danger"); return redirect(request.url)
        original=secure_filename(file.filename)
        if not original.lower().endswith((".pdf",".docx")):
            flash("Only PDF and DOCX files are supported.", "danger"); return redirect(request.url)
        stored=f"{uuid.uuid4().hex}_{original}"
        path=os.path.join(app.config["UPLOAD_FOLDER"],stored); file.save(path)
        try: extracted=extract_text_from_file(path,original)
        except Exception as exc:
            os.remove(path); flash(f"Could not read document: {exc}", "danger"); return redirect(request.url)
        contract=Contract(user_id=current_user.id,title=title or os.path.splitext(original)[0],
                          counterparty=counterparty,file_name=original,stored_name=stored,extracted_text=extracted)
        db.session.add(contract); db.session.flush()
        result=analyze_contract(extracted)
        contract.summary=result["summary"]
        db.session.add(Analysis(contract_id=contract.id,summary=result["summary"],findings_json=json.dumps(result)))
        for item in result["obligations"]:
            due=None
            for candidate in item["date_candidates"]:
                from ai_engine import _parse_date
                due=_parse_date(candidate)
                if due: break
            db.session.add(Obligation(contract_id=contract.id,title=item["title"],description=item["description"],
                                      due_date=due,priority=item["priority"]))
        log_action(f"Uploaded and analyzed contract: {contract.title}")
        db.session.commit()
        flash(f"Contract uploaded. {len(result['obligations'])} possible obligations identified; please review them.", "success")
        return redirect(url_for("contract_detail",contract_id=contract.id))
    return render_template("upload.html")

@app.route("/contracts/<int:contract_id>")
@login_required
def contract_detail(contract_id):
    c=owned_contract(contract_id)
    analysis=Analysis.query.filter_by(contract_id=c.id).order_by(Analysis.created_at.desc()).first()
    result=json.loads(analysis.findings_json) if analysis else {}
    return render_template("contract_detail.html",contract=c,analysis=result)

@app.route("/contracts/<int:contract_id>/edit",methods=["POST"])
@login_required
def edit_contract(contract_id):
    c=owned_contract(contract_id)
    c.title=request.form.get("title",c.title).strip() or c.title
    c.counterparty=request.form.get("counterparty","").strip()
    c.status=request.form.get("status","Active")
    c.start_date=parse_date(request.form.get("start_date")); c.end_date=parse_date(request.form.get("end_date"))
    log_action(f"Updated contract: {c.title}"); db.session.commit()
    flash("Contract details updated.","success"); return redirect(url_for("contract_detail",contract_id=c.id))

@app.route("/contracts/<int:contract_id>/download")
@login_required
def download_contract(contract_id):
    c=owned_contract(contract_id); path=os.path.join(app.config["UPLOAD_FOLDER"],c.stored_name)
    if not os.path.exists(path): abort(404)
    return send_file(path,as_attachment=True,download_name=c.file_name)

@app.route("/contracts/<int:contract_id>/delete",methods=["POST"])
@login_required
def delete_contract(contract_id):
    c=owned_contract(contract_id); path=os.path.join(app.config["UPLOAD_FOLDER"],c.stored_name)
    title=c.title; db.session.delete(c); db.session.commit()
    if os.path.exists(path): os.remove(path)
    log_action(f"Deleted contract: {title}"); db.session.commit()
    flash("Contract deleted.","success"); return redirect(url_for("contracts"))

def parse_date(value):
    if not value: return None
    try: return datetime.strptime(value,"%Y-%m-%d").date()
    except ValueError: return None

@app.route("/obligations")
@login_required
def obligations():
    status=request.args.get("status","")
    query=Obligation.query.join(Contract).filter(Contract.user_id==current_user.id)
    if status: query=query.filter(Obligation.status==status)
    items=query.order_by(Obligation.due_date.asc()).all()
    return render_template("obligations.html",obligations=items,status=status)

@app.route("/obligations/add",methods=["POST"])
@login_required
def add_obligation():
    c=owned_contract(int(request.form["contract_id"]))
    o=Obligation(contract_id=c.id,title=request.form.get("title","").strip(),
        description=request.form.get("description","").strip(),responsible=request.form.get("responsible","").strip(),
        due_date=parse_date(request.form.get("due_date")),priority=request.form.get("priority","Medium"))
    if not o.title: flash("Obligation title is required.","danger")
    else:
        db.session.add(o); log_action(f"Added obligation: {o.title}"); db.session.commit(); flash("Obligation added.","success")
    return redirect(url_for("contract_detail",contract_id=c.id))

@app.route("/obligations/<int:obligation_id>/update",methods=["POST"])
@login_required
def update_obligation(obligation_id):
    o=Obligation.query.join(Contract).filter(Obligation.id==obligation_id,Contract.user_id==current_user.id).first_or_404()
    o.status=request.form.get("status",o.status)
    o.title=request.form.get("title",o.title).strip() or o.title
    o.due_date=parse_date(request.form.get("due_date")) or o.due_date
    log_action(f"Updated obligation: {o.title}"); db.session.commit()
    flash("Obligation updated.","success"); return redirect(request.referrer or url_for("obligations"))

@app.route("/obligations/<int:obligation_id>/delete",methods=["POST"])
@login_required
def delete_obligation(obligation_id):
    o=Obligation.query.join(Contract).filter(Obligation.id==obligation_id,Contract.user_id==current_user.id).first_or_404()
    title=o.title; db.session.delete(o); log_action(f"Deleted obligation: {title}"); db.session.commit()
    flash("Obligation deleted.","success"); return redirect(url_for("obligations"))

@app.route("/notifications")
@login_required
def notifications():
    items=Notification.query.filter_by(user_id=current_user.id).order_by(Notification.created_at.desc()).all()
    # Generate in-app reminders once per obligation/date.
    today=date.today()
    obligations=Obligation.query.join(Contract).filter(Contract.user_id==current_user.id,Obligation.status!="Completed",Obligation.due_date!=None).all()
    existing={n.message for n in items}
    for o in obligations:
        days=(o.due_date-today).days
        if days in (0,1,3,7):
            msg=f"{o.title} is due in {days} day(s) — contract: {o.contract.title}"
            if msg not in existing:
                db.session.add(Notification(user_id=current_user.id,message=msg,kind="Deadline")); existing.add(msg)
    db.session.commit()
    items=Notification.query.filter_by(user_id=current_user.id).order_by(Notification.created_at.desc()).all()
    return render_template("notifications.html",notifications=items)

@app.route("/notifications/<int:nid>/read",methods=["POST"])
@login_required
def read_notification(nid):
    n=Notification.query.filter_by(id=nid,user_id=current_user.id).first_or_404()
    n.read=True; db.session.commit(); return redirect(url_for("notifications"))

@app.route("/reports")
@login_required
def reports():
    contracts=Contract.query.filter_by(user_id=current_user.id).all()
    obligations=Obligation.query.join(Contract).filter(Contract.user_id==current_user.id).all()
    return render_template("reports.html",contracts=contracts,obligations=obligations)

@app.route("/reports/csv")
@login_required
def report_csv():
    output=io.StringIO(); writer=csv.writer(output)
    writer.writerow(["Contract","Counterparty","Obligation","Due date","Priority","Status"])
    items=Obligation.query.join(Contract).filter(Contract.user_id==current_user.id).all()
    for o in items: writer.writerow([o.contract.title,o.contract.counterparty,o.title,o.due_date or "",o.priority,o.status])
    mem=io.BytesIO(output.getvalue().encode("utf-8-sig")); mem.seek(0)
    return send_file(mem,mimetype="text/csv",as_attachment=True,download_name="contract_obligations.csv")

@app.route("/profile",methods=["GET","POST"])
@login_required
def profile():
    if request.method=="POST":
        current_user.name=request.form.get("name",current_user.name).strip()
        db.session.commit(); flash("Profile updated.","success")
    return render_template("profile.html")

@app.route("/health")
def health(): return jsonify(status="ok")

@app.cli.command("init-db")
def init_db():
    db.create_all(); print("Database tables created.")

@app.cli.command("check-reminders")
def check_reminders():
    """Create in-app reminders. Schedule this command daily in production."""
    today=date.today()
    users=User.query.all()
    for user in users:
        obs=Obligation.query.join(Contract).filter(Contract.user_id==user.id,Obligation.status!="Completed",Obligation.due_date!=None).all()
        for o in obs:
            days=(o.due_date-today).days
            if days in (0,1,3,7):
                msg=f"{o.title} is due in {days} day(s) — contract: {o.contract.title}"
                if not Notification.query.filter_by(user_id=user.id,message=msg).first():
                    db.session.add(Notification(user_id=user.id,message=msg,kind="Deadline"))
    db.session.commit(); print("Reminder check completed.")

with app.app_context():
    db.create_all()

if __name__=="__main__":
    app.run(debug=True)
