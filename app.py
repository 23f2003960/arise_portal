from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime

app = Flask(__name__)

# standard config stuff for flask and sqlite
app.config['SECRET_KEY'] = 'super-secret-key-arise'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///arise.db' # strictly using sqlite as per requirements
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'

# --- Database Models ---
# keeping all models in one file to make submission easier

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(150), unique=True, nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False)
    password_hash = db.Column(db.String(150), nullable=False)
    role = db.Column(db.String(50), nullable=False) # admin, company, student
    status = db.Column(db.String(50), default='active')
    
    # relations to fetch profile data directly from the user object
    student_profile = db.relationship('StudentProfile', backref='user', uselist=False, cascade="all, delete-orphan")
    company_profile = db.relationship('CompanyProfile', backref='user', uselist=False, cascade="all, delete-orphan")

    @property
    def display_id(self):
        # helper to format ids nicely for the frontend (e.g. STU-0001)
        prefix = "STU" if self.role == 'student' else "CMP" if self.role == 'company' else "ADM"
        return f"{prefix}-{self.id:04d}"

class CompanyProfile(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    company_name = db.Column(db.String(150), nullable=False)
    hr_contact = db.Column(db.String(150))
    phone = db.Column(db.String(20))
    website = db.Column(db.String(150))

class StudentProfile(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    full_name = db.Column(db.String(150), nullable=False)
    phone = db.Column(db.String(20))
    course = db.Column(db.String(100))

class PlacementDrive(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    company_id = db.Column(db.Integer, db.ForeignKey('company_profile.id'))
    job_title = db.Column(db.String(150), nullable=False)
    job_description = db.Column(db.Text)
    eligibility_criteria = db.Column(db.Text)
    application_deadline = db.Column(db.Date)
    status = db.Column(db.String(50), default='pending')
    company = db.relationship('CompanyProfile', backref='drives')

class Application(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('student_profile.id'))
    drive_id = db.Column(db.Integer, db.ForeignKey('placement_drive.id'))
    status = db.Column(db.String(50), default='applied') # applied, shortlisted, selected, rejected
    applied_on = db.Column(db.DateTime, default=datetime.utcnow)
    
    student = db.relationship('StudentProfile', backref='applications')
    drive = db.relationship('PlacementDrive', backref='applications')

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


# --- Authentication Routes ---

@app.route('/')
def index():
    # just redirect to login if they hit the base url
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        user = User.query.filter_by(username=request.form.get('username')).first()
        # check if user exists and password matches
        if user and check_password_hash(user.password_hash, request.form.get('password')):
            if user.status == 'blacklisted':
                flash('Your account is blacklisted. Contact admin.', 'danger')
                return redirect(url_for('login'))
            if user.status == 'pending':
                flash('Account is still pending admin approval.', 'warning')
                return redirect(url_for('login'))
                
            login_user(user)
            # route them to their specific dashboard
            if user.role == 'admin': return redirect(url_for('admin_dashboard'))
            elif user.role == 'company': return redirect(url_for('company_dashboard'))
            elif user.role == 'student': return redirect(url_for('student_dashboard'))
            
        flash('Invalid Credentials', 'danger')
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        # grab all form data
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        role = request.form.get('role')
        name = request.form.get('name')
        
        # backend validation: check for duplicates
        if User.query.filter((User.username == username) | (User.email == email)).first():
            flash('Username or Email already registered.', 'danger')
            return redirect(url_for('register'))
            
        # hash password for security
        hashed_pw = generate_password_hash(password)
        # companies need admin approval, students are active right away
        status = 'pending' if role == 'company' else 'active'
        
        new_user = User(username=username, email=email, password_hash=hashed_pw, role=role, status=status)
        db.session.add(new_user)
        db.session.commit() # commit early to get the user.id for profiles
        
        if role == 'student':
            profile = StudentProfile(user_id=new_user.id, full_name=name, course=request.form.get('course'), phone=request.form.get('phone'))
            db.session.add(profile)
        else:
            profile = CompanyProfile(user_id=new_user.id, company_name=name, hr_contact=request.form.get('hr_contact'), phone=request.form.get('phone'), website=request.form.get('website'))
            db.session.add(profile)
        
        db.session.commit()
        flash('Registration successful! ' + ('Awaiting Admin Approval.' if role=='company' else 'Please login.'), 'success')
        return redirect(url_for('login'))
        
    return render_template('register.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))


# --- Admin Routes ---

@app.route('/admin')
@login_required
def admin_dashboard():
    if current_user.role != 'admin': 
        return "Unauthorized", 403
        
    # getting stats for the top cards
    stats = {
        'students': User.query.filter_by(role='student').count(),
        'companies': User.query.filter_by(role='company').count(),
        'drives': PlacementDrive.query.count(),
        'applications': Application.query.count()
    }
    
    # check what view the admin clicked on the sidebar (default is dashboard)
    view_mode = request.args.get('view', 'dashboard')
    search_query = request.args.get('search', '').strip()
    search_results = None

    # handle global search
    if search_query:
        search_id = None
        if search_query.upper().startswith('STU-') or search_query.upper().startswith('CMP-'):
            try: search_id = int(search_query.split('-')[1])
            except: pass
        elif search_query.isdigit(): 
            search_id = int(search_query)

        q = User.query.filter(User.role.in_(['student', 'company']))
        if search_id:
            search_results = q.filter(User.id == search_id).all()
        else:
            search_results = q.outerjoin(StudentProfile).outerjoin(CompanyProfile).filter(
                (User.email.ilike(f'%{search_query}%')) | 
                (StudentProfile.full_name.ilike(f'%{search_query}%')) | 
                (CompanyProfile.company_name.ilike(f'%{search_query}%'))
            ).all()

    # fetch data based on the view
    companies = User.query.filter_by(role='company').all()
    students = User.query.filter_by(role='student').all()
    drives = PlacementDrive.query.all()
    
    # pull pending approvals to show at the top of the dashboard so admin doesn't miss them
    pending_users = User.query.filter_by(status='pending').all()
    pending_drives = PlacementDrive.query.filter_by(status='pending').all()
    
    return render_template(
        'admin_dashboard.html', 
        stats=stats, companies=companies, students=students, 
        drives=drives, search_query=search_query, search_results=search_results,
        view_mode=view_mode, pending_users=pending_users, pending_drives=pending_drives
    )

@app.route('/admin/action/user/<int:id>/<action>', methods=['POST'])
@login_required
def admin_user_action(id, action):
    if current_user.role == 'admin':
        user = User.query.get(id)
        if action == 'approve': 
            user.status = 'active'
        elif action in ['reject', 'blacklist']: 
            user.status = 'blacklisted'
        db.session.commit()
        flash(f'{user.display_id} status updated.', 'success')
    return redirect(request.referrer) # goes back to wherever they clicked the button

@app.route('/admin/action/drive/<int:id>/<action>', methods=['POST'])
@login_required
def admin_drive_action(id, action):
    if current_user.role == 'admin':
        drive = PlacementDrive.query.get(id)
        if action == 'approve': 
            drive.status = 'approved'
        elif action == 'reject': 
            drive.status = 'rejected'
        db.session.commit()
        flash('Drive status updated.', 'success')
    return redirect(request.referrer)


# --- Company Routes ---

@app.route('/company')
@login_required
def company_dashboard():
    if current_user.role != 'company': 
        return "Unauthorized", 403
    drives = PlacementDrive.query.filter_by(company_id=current_user.company_profile.id).all()
    applications = Application.query.join(PlacementDrive).filter(PlacementDrive.company_id == current_user.company_profile.id).all()
    return render_template('company_dashboard.html', drives=drives, applications=applications)

@app.route('/company/create_drive', methods=['POST'])
@login_required
def create_drive():
    if current_user.role == 'company':
        # parsing the date string from html5 date input
        deadline_str = request.form.get('deadline')
        deadline_date = datetime.strptime(deadline_str, '%Y-%m-%d').date() if deadline_str else None
        
        new_drive = PlacementDrive(
            company_id=current_user.company_profile.id, 
            job_title=request.form.get('title'),
            job_description=request.form.get('desc'), 
            eligibility_criteria=request.form.get('eligibility'),
            application_deadline=deadline_date, 
            status='pending' # always pending until admin approves
        )
        db.session.add(new_drive)
        db.session.commit()
        flash('Drive submitted for admin approval.', 'success')
    return redirect(url_for('company_dashboard'))

@app.route('/company/update_application/<int:app_id>', methods=['POST'])
@login_required
def update_application(app_id):
    if current_user.role == 'company':
        application = Application.query.get(app_id)
        application.status = request.form.get('status')
        db.session.commit()
        flash('Applicant status updated.', 'success')
    return redirect(url_for('company_dashboard'))


# --- Student Routes ---

@app.route('/student')
@login_required
def student_dashboard():
    if current_user.role != 'student': 
        return "Unauthorized", 403
        
    search_query = request.args.get('search', '')
    query = PlacementDrive.query.filter_by(status='approved')
    
    # filter jobs if they searched
    if search_query: 
        query = query.filter(PlacementDrive.job_title.ilike(f'%{search_query}%'))
        
    drives = query.all()
    applications = Application.query.filter_by(student_id=current_user.student_profile.id).all()
    
    # list comprehension to easily check if student already applied to a drive in the jinja template
    applied_ids = [app.drive_id for app in applications]
    
    return render_template('student_dashboard.html', drives=drives, applications=applications, applied_ids=applied_ids, search_query=search_query)

@app.route('/student/apply/<int:drive_id>', methods=['POST'])
@login_required
def apply_drive(drive_id):
    if current_user.role == 'student':
        # extra backend validation to prevent duplicate applications
        if not Application.query.filter_by(student_id=current_user.student_profile.id, drive_id=drive_id).first():
            db.session.add(Application(student_id=current_user.student_profile.id, drive_id=drive_id))
            db.session.commit()
            flash('Application submitted!', 'success')
    return redirect(url_for('student_dashboard'))


# --- API Endpoint (Optional feature milestone) ---

@app.route('/api/jobs', methods=['GET'])
def api_get_jobs():
    # simple json api to fetch live jobs
    drives = PlacementDrive.query.filter_by(status='approved').all()
    jobs_list = [{"id": d.id, "title": d.job_title, "company": d.company.company_name, "eligibility": d.eligibility_criteria, "deadline": str(d.application_deadline)} for d in drives]
    return jsonify({"approved_jobs": jobs_list}), 200


# --- App Startup & DB Init ---
with app.app_context():
    # db.drop_all() # left this commented out so it doesn't wipe my test data
    db.create_all() # programmatically create db as per requirements
    
    # auto-create the super admin if it doesn't exist
    if not User.query.filter_by(role='admin').first():
        admin = User(username='admin', email='admin@arise.com', role='admin', status='active')
        admin.password_hash = generate_password_hash('admin123')
        db.session.add(admin)
        db.session.commit()

if __name__ == '__main__':
    app.run(debug=True)