from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
from flask_migrate import Migrate

# ------------------- Initialize App -------------------
app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///campusconnect.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# ------------------- Initialize DB -------------------
db = SQLAlchemy(app)
migrate = Migrate(app, db)

# ------------------- Models -------------------
class Issue(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_name = db.Column(db.String(100), nullable=False)
    student_id = db.Column(db.String(50), nullable=False)
    description = db.Column(db.Text, nullable=False)
    location = db.Column(db.String(200), nullable=False)
    category = db.Column(db.String(50), nullable=False)
    department = db.Column(db.String(50), nullable=False)
    priority = db.Column(db.String(20), nullable=False)
    status = db.Column(db.String(20), default='Pending')
    date_reported = db.Column(db.DateTime, default=datetime.utcnow)
    image_url = db.Column(db.String(500))

class Staff(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    department = db.Column(db.String(50), nullable=False)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

# ------------------- AI Logic -------------------
def categorize_issue(description):
    keywords = {
        'Infrastructure': ['broken', 'repair', 'fix', 'damaged', 'crack', 'leak', 'fan', 'light', 'door', 'window', 'ac', 'projector', 'chair', 'desk', 'bench'],
        'Cleanliness': ['dirty', 'clean', 'trash', 'dustbin', 'garbage', 'wash', 'sweep', 'mop', 'toilet', 'bathroom', 'washroom', 'floor','dust','hostel','drinking water'],
        'Safety': ['unsafe','dogs', 'danger', 'security', 'emergency', 'fire', 'hazard', 'lock', 'gate', 'alarm'],
        'IT': ['wifi', 'internet', 'computer', 'network', 'printer', 'software', 'login', 'password', 'system', 'lab'],
        'Transport': ['bus', 'vehicle', 'parking', 'shuttle', 'transport', 'auto', 'rickshaw', 'bus timings','bus stop']
    }

    department_map = {
        'Infrastructure': 'Facilities',
        'Cleanliness': 'Housekeeping',
        'Safety': 'Security',
        'IT': 'IT Support',
        'Transport': 'Transport'
    }

    lower_desc = description.lower()
    for category, words in keywords.items():
        if any(word in lower_desc for word in words):
            return category, department_map[category]
    return 'General', 'Administration'

def get_priority(description):
    urgent_keywords = ['emergency', 'urgent', 'danger', 'unsafe', 'broken', 'leak', 'fire', 'critical', 
                       'water leakage','electricity issues','fan not working','projector not working',
                       'broken window glass','exposed wires','fire hazard','lockdown/door issue','bathroom overflow']
    lower_desc = description.lower()
    if any(word in lower_desc for word in urgent_keywords):
        return 'High'
    elif len(description) > 100:
        return 'Medium'
    return 'Low'

# ------------------- Routes -------------------

# Landing page
@app.route('/landing', methods=['GET', 'POST'])
def landing():
    if request.method == 'POST':
        session['college_name'] = request.form['college_name']
        session['college_id'] = request.form['college_id']
        return redirect(url_for('index'))
    return render_template('landing.html')

# Main index
@app.route('/')
def index():
    if 'college_name' not in session or 'college_id' not in session:
        return redirect(url_for('landing'))
    return render_template('index.html')

@app.route('/student')
def student_portal():
    return render_template('student.html')

@app.route('/staff-login', methods=['GET', 'POST'])
def staff_login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        staff = Staff.query.filter_by(username=username).first()
        if staff and staff.check_password(password):
            session['staff_id'] = staff.id
            session['department'] = staff.department
            session['username'] = staff.username
            return redirect(url_for('staff_portal'))
        else:
            flash('Invalid credentials', 'danger')
    return render_template('staff_login.html')

@app.route('/staff-logout')
def staff_logout():
    session.clear()
    return redirect(url_for('index'))

@app.route('/staff')
def staff_portal():
    if 'staff_id' not in session:
        flash('Please login first', 'warning')
        return redirect(url_for('staff_login'))

    dept = session['department']
    issues = Issue.query.filter_by(department=dept).order_by(Issue.date_reported.desc()).all()
    stats = {
        'total': len(issues),
        'pending': sum(1 for i in issues if i.status=='Pending'),
        'in_progress': sum(1 for i in issues if i.status=='In Progress'),
        'resolved': sum(1 for i in issues if i.status=='Resolved')
    }
    return render_template('staff_dashboard.html', issues=issues, stats=stats)

# Submit Issue
@app.route('/submit-issue', methods=['POST'])
def submit_issue():
    student_name = request.form['student_name']
    student_id = request.form['student_id']
    description = request.form['description']
    location = request.form['location']

    category, department = categorize_issue(description)
    priority = get_priority(description)

    new_issue = Issue(
        student_name=student_name,
        student_id=student_id,
        description=description,
        location=location,
        category=category,
        department=department,
        priority=priority
    )
    db.session.add(new_issue)
    db.session.commit()

    # --- Calculate department progress ---
    total_issues = Issue.query.filter_by(department=department).count()
    pending = Issue.query.filter_by(department=department, status='Pending').count()
    in_progress = Issue.query.filter_by(department=department, status='In Progress').count()
    resolved = Issue.query.filter_by(department=department, status='Resolved').count()

    progress = {
        'pending': int((pending/total_issues)*100) if total_issues else 0,
        'in_progress': int((in_progress/total_issues)*100) if total_issues else 0,
        'resolved': int((resolved/total_issues)*100) if total_issues else 0
    }

    tracking_id = f"CC-{new_issue.id}"

    return render_template('issue_submitted.html', 
                           tracking_id=tracking_id,
                           category=category,
                           department=department,
                           priority=priority,
                           progress=progress)

# Track Progress API
@app.route('/track-progress/<tracking_id>')
def track_progress(tracking_id):
    try:
        issue_id = int(tracking_id.replace('CC-', ''))
    except ValueError:
        return jsonify({'success': False, 'message': 'Invalid Tracking ID'})

    issue = Issue.query.get(issue_id)
    if issue:
        total_issues = Issue.query.filter_by(department=issue.department).count()
        pending = Issue.query.filter_by(department=issue.department, status='Pending').count()
        in_progress = Issue.query.filter_by(department=issue.department, status='In Progress').count()
        resolved = Issue.query.filter_by(department=issue.department, status='Resolved').count()
        return jsonify({
            'success': True,
            'pending': int((pending/total_issues)*100) if total_issues else 0,
            'in_progress': int((in_progress/total_issues)*100) if total_issues else 0,
            'resolved': int((resolved/total_issues)*100) if total_issues else 0
        })
    return jsonify({'success': False, 'message': 'Tracking ID not found'})

# Update Issue Status
@app.route('/update-status/<int:issue_id>', methods=['POST'])
def update_status(issue_id):
    issue = Issue.query.get(issue_id)
    if issue:
        issue.status = request.json.get('status')
        db.session.commit()
        return jsonify({'success': True})
    return jsonify({'success': False})

# ------------------- Initialize DB with sample staff -------------------
with app.app_context():
    db.create_all()
    if Staff.query.count() == 0:
        sample_staff = [
            Staff(username="infra_staff", password_hash=generate_password_hash("1234"), department="Facilities"),
            Staff(username="clean_staff", password_hash=generate_password_hash("1234"), department="Housekeeping"),
            Staff(username="it_staff", password_hash=generate_password_hash("1234"), department="IT Support")
            
        ]
        db.session.add_all(sample_staff)
        db.session.commit()

@app.route('/admin-db')
def admin_db():
    issues = Issue.query.all()
    staff = Staff.query.all()

    # ✅ ADD THESE LINES
    infra_issues = Issue.query.filter_by(category='Infrastructure').all()
    clean_issues = Issue.query.filter_by(category='Cleaning').all()
    it_issues = Issue.query.filter_by(category='IT').all()

    # ✅ UPDATE RETURN
    return render_template(
        "admin_db.html",
        issues=issues,
        staff=staff,
        infra_issues=infra_issues,
        clean_issues=clean_issues,
        it_issues=it_issues
    )

if __name__ == '__main__':
    app.run(debug=True)
