from flask import Flask, render_template, request, send_file, redirect, url_for, flash, jsonify, session
import os
import time
import json
import secrets
from werkzeug.utils import secure_filename
import socket
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
from datetime import datetime

app = Flask(__name__)
app.secret_key = 'your-secret-key-change-this-in-production-12345'

# Configuration
UPLOAD_FOLDER = 'uploads'
USERS_FOLDER = 'user_data'
SHARED_FOLDER = 'shared_files'
ALLOWED_EXTENSIONS = {'txt', 'pdf', 'png', 'jpg', 'jpeg', 'gif', 'zip', 'doc', 'docx', 'mp4', 'mp3', 'mov', 'avi', 'mkv', 'wav', 'flac', 'aac', '7z', 'rar', 'tar'}
MAX_FILE_SIZE = 50 * 1024 * 1024 * 1024  # 50GB

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['USERS_FOLDER'] = USERS_FOLDER
app.config['SHARED_FOLDER'] = SHARED_FOLDER
app.config['MAX_CONTENT_LENGTH'] = MAX_FILE_SIZE

# Create directories
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(USERS_FOLDER, exist_ok=True)
os.makedirs(SHARED_FOLDER, exist_ok=True)

upload_progress = {}

# User management system
USERS_FILE = os.path.join(USERS_FOLDER, 'users.json')
SHARED_FILES_FILE = os.path.join(USERS_FOLDER, 'shared_files.json')

def load_users():
    """Load users from JSON file"""
    if os.path.exists(USERS_FILE):
        with open(USERS_FILE, 'r') as f:
            return json.load(f)
    else:
        # Default users (admin + sample user)
        default_users = {
            'admin': {
                'password': generate_password_hash('1810200'),
                'role': 'admin',
                'created_at': datetime.now().isoformat()
            },
        }
        save_users(default_users)
        return default_users

def save_users(users):
    """Save users to JSON file"""
    with open(USERS_FILE, 'w') as f:
        json.dump(users, f, indent=4)

def load_shared_files():
    """Load shared files data"""
    if os.path.exists(SHARED_FILES_FILE):
        with open(SHARED_FILES_FILE, 'r') as f:
            return json.load(f)
    return {}

def save_shared_files(shared_files):
    """Save shared files data"""
    with open(SHARED_FILES_FILE, 'w') as f:
        json.dump(shared_files, f, indent=4)

def get_user_folder(username):
    """Get user's personal folder path"""
    user_folder = os.path.join(UPLOAD_FOLDER, username)
    os.makedirs(user_folder, exist_ok=True)
    return user_folder

def generate_share_code():
    """Generate unique share code"""
    return secrets.token_urlsafe(8)

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('logged_in'):
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('logged_in'):
            return redirect(url_for('login'))
        if session.get('role') != 'admin':
            flash('Admin access required', 'error')
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    return decorated_function

def get_local_ip():
    """Get the local IP address of the machine"""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except:
        return "127.0.0.1"

def format_size(size_bytes):
    """Format file size in human-readable format"""
    if size_bytes == 0:
        return "0 B"
    
    size_names = ["B", "KB", "MB", "GB", "TB"]
    i = 0
    while size_bytes >= 1024 and i < len(size_names) - 1:
        size_bytes /= 1024.0
        i += 1
    
    return f"{size_bytes:.2f} {size_names[i]}"

def format_speed(bytes_per_sec):
    """Format speed in human-readable format"""
    if bytes_per_sec == 0:
        return "0 B/s"
    
    size_names = ["B/s", "KB/s", "MB/s", "GB/s"]
    i = 0
    while bytes_per_sec >= 1024 and i < len(size_names) - 1:
        bytes_per_sec /= 1024.0
        i += 1
    
    return f"{bytes_per_sec:.2f} {size_names[i]}"

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# Load data on startup
users_db = load_users()
shared_files_db = load_shared_files()

@app.route('/')
@login_required
def index():
    username = session.get('username')
    user_role = session.get('role')
    
    files = []
    shared_with_me = []
    total_size = 0
    
    try:
        if user_role == 'admin':
            # Admin can see all files from all users
            for user in os.listdir(app.config['UPLOAD_FOLDER']):
                user_path = os.path.join(app.config['UPLOAD_FOLDER'], user)
                if os.path.isdir(user_path):
                    for filename in os.listdir(user_path):
                        filepath = os.path.join(user_path, filename)
                        if os.path.isfile(filepath):
                            file_size = os.path.getsize(filepath)
                            mod_time = os.path.getmtime(filepath)
                            files.append({
                                'name': filename,
                                'size': file_size,
                                'size_formatted': format_size(file_size),
                                'url': f"/download/{user}/{filename}",
                                'upload_time': mod_time,
                                'owner': user,
                                'owner_username': user,
                                'type': 'personal'
                            })
                            total_size += file_size
        else:
            # Regular users can only see their own files
            user_folder = get_user_folder(username)
            for filename in os.listdir(user_folder):
                filepath = os.path.join(user_folder, filename)
                if os.path.isfile(filepath):
                    file_size = os.path.getsize(filepath)
                    mod_time = os.path.getmtime(filepath)
                    files.append({
                        'name': filename,
                        'size': file_size,
                        'size_formatted': format_size(file_size),
                        'url': f"/download/{username}/{filename}",
                        'upload_time': mod_time,
                        'owner': 'You',
                        'owner_username': username,
                        'type': 'personal'
                    })
                    total_size += file_size
        
        # Get files shared with this user
        for share_id, share_data in shared_files_db.items():
            if username in share_data.get('shared_with', []):
                owner = share_data['owner']
                filename = share_data['filename']
                filepath = os.path.join(app.config['UPLOAD_FOLDER'], owner, filename)
                if os.path.exists(filepath):
                    file_size = os.path.getsize(filepath)
                    shared_with_me.append({
                        'name': filename,
                        'size': file_size,
                        'size_formatted': format_size(file_size),
                        'url': f"/shared/{share_id}",
                        'upload_time': share_data['shared_at'],
                        'owner': f"{owner} (Shared)",
                        'owner_username': owner,
                        'type': 'shared',
                        'share_id': share_id
                    })
        
        # Sort files by upload time (newest first)
        files.sort(key=lambda x: x['upload_time'], reverse=True)
        shared_with_me.sort(key=lambda x: x['upload_time'], reverse=True)
        
    except Exception as e:
        flash(f'Error reading files: {str(e)}', 'error')
    
    local_ip = get_local_ip()
    
    # Get list of other users for the upload dropdown
    other_users = []
    for user in users_db:
        if user != username:
            other_users.append(user)
    
    return render_template('index.html', 
                         files=files, 
                         shared_files=shared_with_me,
                         local_ip=local_ip, 
                         total_size=format_size(total_size), 
                         username=username,
                         user_role=user_role,
                         total_users=len(users_db),
                         users_db=users_db,
                         other_users=other_users)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if session.get('logged_in'):
        return redirect(url_for('index'))
    
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        
        if username in users_db and check_password_hash(users_db[username]['password'], password):
            session['logged_in'] = True
            session['username'] = username
            session['role'] = users_db[username]['role']
            flash(f'Login successful! Welcome {username}', 'success')
            return redirect(url_for('index'))
        else:
            flash('Invalid username or password', 'error')
    
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out successfully', 'info')
    return redirect(url_for('login'))

@app.route('/upload', methods=['POST'])
@login_required
def upload_file():
    try:
        if 'file' not in request.files:
            return jsonify({'success': False, 'error': 'No file selected'}), 400
        
        file = request.files['file']
        upload_destination = request.form.get('upload_destination', 'myself')  # 'myself' or username
        
        if file.filename == '':
            return jsonify({'success': False, 'error': 'No file selected'}), 400
        
        if file and allowed_file(file.filename):
            current_user = session.get('username')
            filename = secure_filename(file.filename)
            
            # Determine destination folder
            if upload_destination == 'myself':
                # Upload to own folder
                destination_user = current_user
                destination_type = f"your folder ({current_user})"
                message_type = "uploaded to your folder"
            else:
                # Upload to another user's folder
                destination_user = upload_destination
                destination_type = f"{destination_user}'s folder"
                message_type = f"sent to {destination_user}"
                
                # Check if destination user exists
                if destination_user not in users_db:
                    return jsonify({'success': False, 'error': f'User {destination_user} does not exist'}), 400
            
            user_folder = get_user_folder(destination_user)
            filepath = os.path.join(user_folder, filename)
            
            # Check if file already exists
            if os.path.exists(filepath):
                return jsonify({'success': False, 'error': 'File already exists in destination'}), 400
            
            # Initialize progress tracking
            upload_id = f"{int(time.time())}_{filename}"
            start_time = time.time()
            upload_progress[upload_id] = {
                'filename': filename,
                'total': 0,
                'uploaded': 0,
                'percentage': 0,
                'speed': '0 B/s',
                'start_time': start_time,
                'status': 'uploading',
                'destination': destination_type
            }
            
            # Save the file
            file.save(filepath)
            
            # Calculate actual file size and speed
            end_time = time.time()
            actual_size = os.path.getsize(filepath)
            upload_time = end_time - start_time
            speed = actual_size / upload_time if upload_time > 0 else 0
            
            # Update progress to completed
            upload_progress[upload_id] = {
                'filename': filename,
                'total': actual_size,
                'uploaded': actual_size,
                'percentage': 100,
                'speed': format_speed(speed),
                'status': 'completed',
                'upload_time': upload_time,
                'destination': destination_type
            }
            
            message = f'File "{filename}" {message_type} successfully'
            
            return jsonify({
                'success': True, 
                'message': message,
                'filename': filename,
                'upload_id': upload_id,
                'size': actual_size,
                'speed': format_speed(speed),
                'upload_time': f'{upload_time:.2f}s',
                'destination': destination_type
            })
        else:
            return jsonify({
                'success': False, 
                'error': 'File type not allowed. Allowed types: ' + ', '.join(ALLOWED_EXTENSIONS)
            }), 400
            
    except Exception as e:
        return jsonify({'success': False, 'error': f'Upload failed: {str(e)}'}), 500

@app.route('/upload_progress/<upload_id>')
@login_required
def get_upload_progress(upload_id):
    """Get upload progress for a file"""
    progress = upload_progress.get(upload_id, {
        'percentage': 0,
        'speed': '0 B/s',
        'status': 'unknown',
        'destination': 'Unknown'
    })
    return jsonify(progress)

@app.route('/download/<user>/<filename>')
@login_required
def download_file(user, filename):
    try:
        username = session.get('username')
        user_role = session.get('role')
        
        # Check permissions
        if user_role != 'admin' and user != username:
            # Check if file is shared with this user
            file_is_shared = False
            for share_id, share_data in shared_files_db.items():
                if (share_data['owner'] == user and 
                    share_data['filename'] == filename and 
                    username in share_data.get('shared_with', [])):
                    file_is_shared = True
                    break
            
            if not file_is_shared:
                flash('Access denied: You can only download your own files or files shared with you', 'error')
                return redirect(url_for('index'))
        
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], user, filename)
        if os.path.exists(file_path):
            return send_file(file_path, as_attachment=True)
        else:
            flash('File not found', 'error')
            return redirect(url_for('index'))
    except Exception as e:
        flash(f'Download error: {str(e)}', 'error')
        return redirect(url_for('index'))

@app.route('/shared/<share_id>')
@login_required
def download_shared_file(share_id):
    """Download shared file using share ID"""
    try:
        username = session.get('username')
        
        if share_id in shared_files_db:
            share_data = shared_files_db[share_id]
            if username in share_data.get('shared_with', []) or session.get('role') == 'admin':
                file_path = os.path.join(app.config['UPLOAD_FOLDER'], share_data['owner'], share_data['filename'])
                if os.path.exists(file_path):
                    return send_file(file_path, as_attachment=True)
                else:
                    flash('Shared file not found', 'error')
            else:
                flash('Access denied to this shared file', 'error')
        else:
            flash('Invalid share link', 'error')
        
        return redirect(url_for('index'))
    except Exception as e:
        flash(f'Download error: {str(e)}', 'error')
        return redirect(url_for('index'))

@app.route('/delete/<user>/<filename>')
@login_required
def delete_file(user, filename):
    try:
        username = session.get('username')
        user_role = session.get('role')
        
        # Check permissions
        if user_role != 'admin' and user != username:
            flash('Access denied: You can only delete your own files', 'error')
            return redirect(url_for('index'))
        
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], user, filename)
        if os.path.exists(file_path):
            # Remove any share records for this file
            shares_to_remove = []
            for share_id, share_data in shared_files_db.items():
                if share_data['owner'] == user and share_data['filename'] == filename:
                    shares_to_remove.append(share_id)
            
            for share_id in shares_to_remove:
                del shared_files_db[share_id]
            save_shared_files(shared_files_db)
            
            os.remove(file_path)
            flash(f'File "{filename}" deleted successfully', 'success')
        else:
            flash('File not found', 'error')
    except Exception as e:
        flash(f'Error deleting file: {str(e)}', 'error')
    
    return redirect(url_for('index'))

@app.route('/share_file', methods=['POST'])
@login_required
def share_file():
    """Share a file with other users"""
    try:
        username = session.get('username')
        filename = request.form.get('filename')
        target_users = request.form.getlist('share_with')  # List of usernames
        
        if not filename or not target_users:
            flash('Please select a file and at least one user to share with', 'error')
            return redirect(url_for('index'))
        
        # Verify file exists and belongs to user
        file_path = os.path.join(get_user_folder(username), filename)
        if not os.path.exists(file_path):
            flash('File not found', 'error')
            return redirect(url_for('index'))
        
        # Create share record
        share_id = generate_share_code()
        shared_files_db[share_id] = {
            'owner': username,
            'filename': filename,
            'shared_with': target_users,
            'shared_at': datetime.now().isoformat(),
            'share_id': share_id
        }
        save_shared_files(shared_files_db)
        
        flash(f'File "{filename}" shared successfully with {len(target_users)} user(s)', 'success')
        return redirect(url_for('index'))
        
    except Exception as e:
        flash(f'Error sharing file: {str(e)}', 'error')
        return redirect(url_for('index'))

@app.route('/unshare_file/<share_id>')
@login_required
def unshare_file(share_id):
    """Stop sharing a file"""
    try:
        username = session.get('username')
        
        if share_id in shared_files_db:
            share_data = shared_files_db[share_id]
            if share_data['owner'] == username or session.get('role') == 'admin':
                del shared_files_db[share_id]
                save_shared_files(shared_files_db)
                flash('File sharing stopped successfully', 'success')
            else:
                flash('Access denied: You can only unshare your own files', 'error')
        else:
            flash('Share not found', 'error')
            
    except Exception as e:
        flash(f'Error unsharing file: {str(e)}', 'error')
    
    return redirect(url_for('index'))

@app.route('/admin/users')
@admin_required
def admin_users():
    """Admin page to manage users"""
    return render_template('admin_users.html', 
                         users=users_db, 
                         username=session.get('username'))

@app.route('/admin/add_user', methods=['POST'])
@admin_required
def add_user():
    """Add new user (admin only)"""
    try:
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        role = request.form.get('role', 'user')
        
        if not username or not password:
            flash('Username and password are required', 'error')
            return redirect(url_for('admin_users'))
        
        if username in users_db:
            flash('Username already exists', 'error')
            return redirect(url_for('admin_users'))
        
        # Add new user
        users_db[username] = {
            'password': generate_password_hash(password),
            'role': role,
            'created_at': datetime.now().isoformat()
        }
        save_users(users_db)
        
        # Create user folder
        get_user_folder(username)
        
        flash(f'User {username} created successfully', 'success')
        return redirect(url_for('admin_users'))
        
    except Exception as e:
        flash(f'Error creating user: {str(e)}', 'error')
        return redirect(url_for('admin_users'))

@app.route('/admin/delete_user/<username>')
@admin_required
def delete_user(username):
    """Delete user (admin only)"""
    try:
        if username == 'admin':
            flash('Cannot delete admin user', 'error')
            return redirect(url_for('admin_users'))
        
        if username in users_db:
            # Delete user's files
            user_folder = get_user_folder(username)
            if os.path.exists(user_folder):
                for file in os.listdir(user_folder):
                    os.remove(os.path.join(user_folder, file))
                os.rmdir(user_folder)
            
            # Remove user from database
            del users_db[username]
            save_users(users_db)
            
            flash(f'User {username} deleted successfully', 'success')
        else:
            flash('User not found', 'error')
            
    except Exception as e:
        flash(f'Error deleting user: {str(e)}', 'error')
    
    return redirect(url_for('admin_users'))

@app.route('/storage_info')
@login_required
def storage_info():
    """Get storage information"""
    try:
        total_size = 0
        file_count = 0
        username = session.get('username')
        user_role = session.get('role')
        
        if user_role == 'admin':
            # Admin sees total storage
            for user in os.listdir(app.config['UPLOAD_FOLDER']):
                user_path = os.path.join(app.config['UPLOAD_FOLDER'], user)
                if os.path.isdir(user_path):
                    for filename in os.listdir(user_path):
                        filepath = os.path.join(user_path, filename)
                        if os.path.isfile(filepath):
                            total_size += os.path.getsize(filepath)
                            file_count += 1
        else:
            # User sees only their storage
            user_folder = get_user_folder(username)
            for filename in os.listdir(user_folder):
                filepath = os.path.join(user_folder, filename)
                if os.path.isfile(filepath):
                    total_size += os.path.getsize(filepath)
                    file_count += 1
        
        return jsonify({
            'success': True,
            'total_size': total_size,
            'total_size_formatted': format_size(total_size),
            'file_count': file_count
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

# Clean up old progress data
def cleanup_old_progress():
    current_time = time.time()
    keys_to_remove = []
    for upload_id, progress in upload_progress.items():
        if current_time - progress.get('start_time', current_time) > 3600:  # 1 hour
            keys_to_remove.append(upload_id)
    
    for key in keys_to_remove:
        del upload_progress[key]

@app.before_request
def before_request():
    cleanup_old_progress()

if __name__ == '__main__':
    local_ip = get_local_ip()
    
    print("\n" + "="*60)
    print("🔒 USER-TO-USER FILE SHARING SERVER")
    print("="*60)
    print(f"📍 Local access:  http://localhost:5000")
    print(f"🌐 Network access: http://{local_ip}:5000")
    print(f"💾 Upload folder: {os.path.abspath(UPLOAD_FOLDER)}")
    print(f"📁 Max file size: {format_size(MAX_FILE_SIZE)}")
    print("\n🔑 DEFAULT LOGIN CREDENTIALS:")
    print("   👤 Admin: admin / admin123 (Full access)")
    print("   👤 User:  lara  / lara123  (Can send files to ashan)")
    print("   👤 User:  ashan / ashan123 (Can receive files from lara)")
    print("\n⭐ FEATURES:")
    print("   ✅ User-to-user direct file transfer")
    print("   ✅ Upload files to any user's folder")
    print("   ✅ Real-time upload progress with destination")
    print("   ✅ File sharing between users")
    print("="*60)
    print("Server starting...")
    print("="*60 + "\n")
    
    app.run(
        host='0.0.0.0', 
        port=5000, 
        debug=True,
        threaded=True
    )