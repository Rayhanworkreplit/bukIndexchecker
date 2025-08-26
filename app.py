import os
import logging
import asyncio
import json
import time
import threading
from pathlib import Path
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, jsonify, Response, send_file, flash, session
from werkzeug.utils import secure_filename
from werkzeug.middleware.proxy_fix import ProxyFix
import checker

# Configure logging
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

# Create Flask app
app = Flask(__name__)
app.secret_key = os.environ.get("SESSION_SECRET", "default_dev_secret_key")
app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1, x_host=1)

# Configuration
UPLOAD_FOLDER = 'uploads'
RESULTS_FOLDER = 'results'
LOGS_FOLDER = 'logs'
ALLOWED_EXTENSIONS = {'txt'}

# Ensure directories exist
for folder in [UPLOAD_FOLDER, RESULTS_FOLDER, LOGS_FOLDER]:
    Path(folder).mkdir(exist_ok=True)

# Global variables for progress tracking
processing_status = {
    'running': False,
    'progress': 0,
    'total': 0,
    'current_url': '',
    'results': [],
    'start_time': None,
    'log_messages': []
}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def check_password():
    """Check if password protection is enabled and validate"""
    required_password = os.environ.get("ACCESS_PASSWORD")
    if not required_password:
        return True  # No password protection
    
    user_password = session.get('authenticated')
    return user_password == required_password

def add_log_message(message):
    """Add a timestamped log message"""
    timestamp = datetime.now().strftime("%H:%M:%S")
    log_entry = f"[{timestamp}] {message}"
    processing_status['log_messages'].append(log_entry)
    logger.info(message)
    
    # Keep only last 100 log messages
    if len(processing_status['log_messages']) > 100:
        processing_status['log_messages'] = processing_status['log_messages'][-100:]

@app.route('/')
def index():
    if not check_password():
        return render_template('login.html')
    return render_template('index.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    required_password = os.environ.get("ACCESS_PASSWORD")
    if not required_password:
        return redirect(url_for('index'))
    
    if request.method == 'POST':
        password = request.form.get('password')
        if password == required_password:
            session['authenticated'] = password
            return redirect(url_for('index'))
        else:
            flash('Invalid password', 'error')
    
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.pop('authenticated', None)
    return redirect(url_for('index'))

@app.route('/upload', methods=['POST'])
def upload_file():
    if not check_password():
        return redirect(url_for('login'))
    
    if 'file' not in request.files:
        flash('No file selected', 'error')
        return redirect(request.url)
    
    file = request.files['file']
    if file.filename == '':
        flash('No file selected', 'error')
        return redirect(request.url)
    
    if file and file.filename and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{timestamp}_{filename}"
        filepath = os.path.join(UPLOAD_FOLDER, filename)
        file.save(filepath)
        
        # Validate file content
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                lines = f.readlines()
            
            urls = []
            for line_num, line in enumerate(lines, 1):
                line = line.strip()
                if not line or line.startswith('#'):
                    continue
                
                # Basic URL validation
                if not (line.startswith('http://') or line.startswith('https://') or '.' in line):
                    flash(f'Invalid URL on line {line_num}: {line}', 'warning')
                    continue
                
                urls.append(line)
            
            if not urls:
                flash('No valid URLs found in file', 'error')
                os.remove(filepath)
                return redirect(url_for('index'))
            
            flash(f'Successfully uploaded {len(urls)} URLs', 'success')
            session['uploaded_file'] = filepath
            return redirect(url_for('results'))
            
        except Exception as e:
            flash(f'Error reading file: {str(e)}', 'error')
            if os.path.exists(filepath):
                os.remove(filepath)
            return redirect(url_for('index'))
    
    flash('Invalid file type. Please upload a .txt file.', 'error')
    return redirect(url_for('index'))

@app.route('/results')
def results():
    if not check_password():
        return redirect(url_for('login'))
    
    uploaded_file = session.get('uploaded_file')
    if not uploaded_file or not os.path.exists(uploaded_file):
        flash('No file uploaded', 'error')
        return redirect(url_for('index'))
    
    return render_template('results.html')

@app.route('/start_check', methods=['POST'])
def start_check():
    if not check_password():
        return jsonify({'error': 'Unauthorized'}), 401
    
    if processing_status['running']:
        return jsonify({'error': 'Check already in progress'}), 400
    
    uploaded_file = session.get('uploaded_file')
    if not uploaded_file or not os.path.exists(uploaded_file):
        return jsonify({'error': 'No file uploaded'}), 400
    
    # Get parameters - MAXIMUM PERFORMANCE SETTINGS
    min_delay = int(request.form.get('min_delay', 1))  # Ultra-fast delays
    max_delay = int(request.form.get('max_delay', 2))  # Minimal delays for maximum throughput
    concurrency = int(request.form.get('concurrency', 25))  # Ultra-high concurrency
    
    # Reset processing status
    processing_status.update({
        'running': True,
        'progress': 0,
        'total': 0,
        'current_url': '',
        'results': [],
        'start_time': time.time(),
        'log_messages': []
    })
    
    # Generate output filename
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_file = os.path.join(RESULTS_FOLDER, f"index_results_{timestamp}.csv")
    session['output_file'] = output_file
    
    # Start processing in background thread
    def run_checker():
        try:
            add_log_message(f"🚀 HIGH-PERFORMANCE CHECKER: Starting with {concurrency} concurrent pages, adaptive delays, and browser pooling...")
            
            # Use high-performance checker with advanced features
            import high_performance_checker
            
            # Create a sync wrapper for the async function
            def sync_progress_callback(current, total, url, result, stats):
                update_progress(current, total, url)
                
            asyncio.run(high_performance_checker.run_high_performance_check(
                input_file=uploaded_file,
                output_file=output_file,
                concurrency=min(concurrency, 8),  # Limit to reasonable max
                min_delay=min_delay,
                max_delay=max_delay,
                whitelist_domains=[],
                use_multiprocessing=False,
                progress_callback=sync_progress_callback
            ))
            processing_status['running'] = False
            add_log_message("Index check completed successfully!")
        except Exception as e:
            processing_status['running'] = False
            add_log_message(f"Error during processing: {str(e)}")
            logger.error(f"Checker error: {e}", exc_info=True)
    
    thread = threading.Thread(target=run_checker)
    thread.daemon = True
    thread.start()
    
    return jsonify({'success': True})

def update_progress(current, total, current_url, result=None):
    """Callback function to update progress"""
    processing_status.update({
        'progress': current,
        'total': total,
        'current_url': current_url
    })
    
    if result:
        processing_status['results'].append(result)
        status = "✓ Indexed" if result['indexed'] else "✗ Not Indexed"
        add_log_message(f"Checked {current_url} - {status} ({result['confidence']} confidence)")
    else:
        add_log_message(f"Checking {current_url}...")

@app.route('/progress')
def progress():
    if not check_password():
        return jsonify({'error': 'Unauthorized'}), 401
    
    return jsonify(processing_status)

@app.route('/progress_stream')
def progress_stream():
    if not check_password():
        return "Unauthorized", 401
    
    def generate():
        while True:
            # Send current status
            data = json.dumps(processing_status)
            yield f"data: {data}\n\n"
            time.sleep(1)
            
            # Stop if not running and no recent activity
            if not processing_status['running'] and processing_status['start_time']:
                if time.time() - processing_status['start_time'] > 300:  # 5 minutes
                    break
    
    return Response(generate(), mimetype='text/plain', headers={
        'Cache-Control': 'no-cache',
        'Connection': 'keep-alive'
    })

@app.route('/download')
def download_results():
    if not check_password():
        return redirect(url_for('login'))
    
    output_file = session.get('output_file')
    if not output_file or not os.path.exists(output_file):
        flash('No results file available', 'error')
        return redirect(url_for('results'))
    
    return send_file(output_file, as_attachment=True, download_name='index_results.csv')

@app.route('/admin')
def admin():
    if not check_password():
        return redirect(url_for('login'))
    
    # Simple admin interface for configuration
    config = {
        'default_min_delay': 8,
        'default_max_delay': 15,
        'max_file_size': '10MB',
        'supported_formats': ['txt']
    }
    return render_template('admin.html', config=config)

@app.errorhandler(404)
def not_found(error):
    return render_template('404.html'), 404

@app.errorhandler(500)
def internal_error(error):
    return render_template('500.html'), 500

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
