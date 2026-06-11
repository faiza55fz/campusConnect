from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, g, make_response
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime, timedelta, timezone
from werkzeug.security import generate_password_hash, check_password_hash
from flask_migrate import Migrate
from functools import wraps
import jwt

# ------------------- Initialize App -------------------
app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///campusconnect.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['JWT_SECRET_KEY'] = 'replace-this-with-a-secure-random-secret'
app.config['JWT_EXP_HOURS'] = 8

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


class Student(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_name = db.Column(db.String(100), nullable=False)
    student_id = db.Column(db.String(50), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


def create_access_token(subject_id, role, name, student_id=None, department=None):
    payload = {
        'sub': str(subject_id),
        'role': role,
        'name': name,
        'student_id': student_id,
        'department': department,
        'iat': datetime.now(timezone.utc),
        'exp': datetime.now(timezone.utc) + timedelta(hours=app.config['JWT_EXP_HOURS'])
    }
    return jwt.encode(payload, app.config['JWT_SECRET_KEY'], algorithm='HS256')


def decode_access_token(token):
    return jwt.decode(token, app.config['JWT_SECRET_KEY'], algorithms=['HS256'])


def auth_required(role=None):
    def decorator(f):
        @wraps(f)
        def wrapped(*args, **kwargs):
            token = request.cookies.get('access_token')
            if not token:
                auth_header = request.headers.get('Authorization', '')
                if auth_header.startswith('Bearer '):
                    token = auth_header.split(' ', 1)[1]

            if not token:
                if request.path.startswith('/update-status'):
                    return jsonify({'success': False, 'message': 'Unauthorized'}), 401
                if role == 'student':
                    return redirect(url_for('student_login'))
                return redirect(url_for('admin_login'))

            try:
                payload = decode_access_token(token)
            except jwt.ExpiredSignatureError:
                if request.path.startswith('/update-status'):
                    return jsonify({'success': False, 'message': 'Session expired'}), 401
                flash('Session expired. Please login again.', 'warning')
                if role == 'student':
                    return redirect(url_for('student_login'))
                return redirect(url_for('admin_login'))
            except jwt.InvalidTokenError:
                if request.path.startswith('/update-status'):
                    return jsonify({'success': False, 'message': 'Invalid token'}), 401
                flash('Invalid session. Please login again.', 'danger')
                if role == 'student':
                    return redirect(url_for('student_login'))
                return redirect(url_for('admin_login'))

            if role and payload.get('role') != role:
                if request.path.startswith('/update-status'):
                    return jsonify({'success': False, 'message': 'Forbidden'}), 403
                flash('You are not authorized to access this page.', 'danger')
                return redirect(url_for('index'))

            g.user = payload
            return f(*args, **kwargs)

        return wrapped

    return decorator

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
    return redirect(url_for('index'))

# Main index
@app.route('/')
def index():
    return render_template('index.html')


@app.route('/student-login', methods=['GET', 'POST'])
def student_login():
    if request.method == 'POST':
        student_id = request.form['student_id']
        password = request.form['password']
        student = Student.query.filter_by(student_id=student_id).first()

        if student and student.check_password(password):
            token = create_access_token(
                subject_id=student.id,
                role='student',
                name=student.student_name,
                student_id=student.student_id
            )
            response = make_response(redirect(url_for('student_portal')))
            response.set_cookie(
                'access_token',
                token,
                httponly=True,
                samesite='Lax',
                secure=False,
                max_age=app.config['JWT_EXP_HOURS'] * 3600
            )
            return response

        flash('Invalid student credentials', 'danger')

    return render_template('student_login.html')

@app.route('/student')
@auth_required(role='student')
def student_portal():
    return render_template(
        'student.html',
        student_name=g.user.get('name'),
        student_id=g.user.get('student_id')
    )


@app.route('/admin-login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        staff = Staff.query.filter_by(username=username).first()

        if staff and staff.check_password(password):
            token = create_access_token(
                subject_id=staff.id,
                role='admin',
                name=staff.username,
                department=staff.department
            )
            response = make_response(redirect(url_for('admin_portal')))
            response.set_cookie(
                'access_token',
                token,
                httponly=True,
                samesite='Lax',
                secure=False,
                max_age=app.config['JWT_EXP_HOURS'] * 3600
            )
            return response

        flash('Invalid admin credentials', 'danger')

    return render_template('admin_login.html')


@app.route('/staff-login', methods=['GET', 'POST'])
def staff_login_redirect():
    return redirect(url_for('admin_login'))


@app.route('/logout')
def logout():
    response = make_response(redirect(url_for('index')))
    response.delete_cookie('access_token')
    return response


@app.route('/staff-logout')
def staff_logout_redirect():
    return redirect(url_for('logout'))


@app.route('/admin')
@auth_required(role='admin')
def admin_portal():
    issues = Issue.query.order_by(Issue.date_reported.desc()).all()
    stats = {
        'total': len(issues),
        'pending': sum(1 for i in issues if i.status == 'Pending'),
        'in_progress': sum(1 for i in issues if i.status == 'In Progress'),
        'resolved': sum(1 for i in issues if i.status == 'Resolved')
    }
    return render_template('staff_dashboard.html', issues=issues, stats=stats)


@app.route('/staff')
def staff_portal_redirect():
    return redirect(url_for('admin_portal'))

# Submit Issue
@app.route('/submit-issue', methods=['POST'])
@auth_required(role='student')
def submit_issue():
    student_name = g.user.get('name')
    student_id = g.user.get('student_id')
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
@auth_required(role='admin')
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

    if Student.query.count() == 0:
        sample_students = [
            Student(student_name='Aisha Khan', student_id='STU1001', password_hash=generate_password_hash('1234')),
            Student(student_name='Rohan Patel', student_id='STU1002', password_hash=generate_password_hash('1234'))
        ]
        db.session.add_all(sample_students)
        db.session.commit()

@app.route('/admin-db')
@auth_required(role='admin')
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
