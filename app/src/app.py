"""
Venture-Mentor Matching Flask Application

A web application for investment managers and commercialization managers
to upload files and run the venture-mentor matching algorithm.
"""

import os
import json
import logging
import tempfile
import shutil
import pandas as pd
from datetime import datetime
from flask import Flask, request, jsonify, render_template_string, send_file
from flask_cors import CORS
from werkzeug.utils import secure_filename
import openai
import uuid
from threading import Thread
import magic
import mimetypes

from venture_matching import Config, VentureMentorMatcher

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)
logger.info("[STARTUP] app.py is starting up...")

# Initialize Flask app
app = Flask(__name__)

# Configure CORS with security restrictions
allowed_origins = [
    'https://*.sydney.edu.au',
    'https://*.usyd.edu.au'
]

# For development, allow localhost
if os.environ.get('FLASK_ENV') == 'development':
    allowed_origins.extend([
        'http://localhost:3000',
        'http://localhost:8000',
        'http://127.0.0.1:3000',
        'http://127.0.0.1:8000'
    ])

CORS(app,
     origins=allowed_origins,
     methods=['GET', 'POST'],  # Only allow necessary methods
     allow_headers=['Content-Type', 'Authorization'],
     expose_headers=['Content-Range', 'X-Content-Range'],
     supports_credentials=True,
     max_age=600  # Cache preflight requests for 10 minutes
)

# Configuration
UPLOAD_FOLDER = 'uploads'
RESULTS_FOLDER = 'app/src/data/results'
ALLOWED_EXTENSIONS = {'json', 'xlsx', 'xls'}

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['RESULTS_FOLDER'] = RESULTS_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 10 * 1024 * 1024  # 10MB max file size (reduced from 16MB)

# Additional security configurations
app.config['SECRET_KEY'] = os.environ.get('FLASK_SECRET_KEY', os.urandom(24))
app.config['SESSION_COOKIE_SECURE'] = True
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'

# Create directories
# os.makedirs(UPLOAD_FOLDER, exist_ok=True)  # Removed: uploads folder should not be created in root
os.makedirs(RESULTS_FOLDER, exist_ok=True)

# Global job progress, results, threads, and abort flags
job_progress = {}
job_results = {}
job_threads = {}
job_abort_flags = {}

# List of workflow steps for progress tracking
WORKFLOW_STEPS = [
    "Uploading files",
    "Extracting text from documents",
    "Merging documents",
    "Generating AI-powered venture profile",
    "Loading mentor data",
    "Generating embeddings",
    "Computing semantic similarities",
    "Clustering and ranking matches",
    "AI-driven alignment scoring",
    "Generating dashboard and reports",
    "Complete"
]

def run_workflow_background(job_id, temp_dir, raw_docs, json_profiles):
    try:
        # Create the timestamped results directory at the very start
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        result_dir = os.path.join(RESULTS_FOLDER, f'matching_results_{timestamp}')
        os.makedirs(result_dir, exist_ok=True)

        job_progress[job_id] = {"step": WORKFLOW_STEPS[0], "percent": 5, "message": "Files uploaded."}
        profiles_dir = os.path.join(temp_dir, 'profiles')
        os.makedirs(profiles_dir, exist_ok=True)
        # Clear the profiles_dir before writing any profiles
        for f in os.listdir(profiles_dir):
            file_path = os.path.join(profiles_dir, f)
            if os.path.isfile(file_path):
                os.remove(file_path)
        if json_profiles:
            job_progress[job_id] = {"step": WORKFLOW_STEPS[1], "percent": 10, "message": "Saving JSON profiles."}
            for file_path in json_profiles:
                if os.path.basename(file_path):
                    shutil.copy2(file_path, os.path.join(profiles_dir, os.path.basename(file_path)))
        elif raw_docs:
            from venture_matching.profile_creator_pro import EnhancedVentureProfileCreator
            client = get_openai_client()
            profile_creator = EnhancedVentureProfileCreator(client)
            merged_content = ""
            document_sources = []
            job_progress[job_id] = {"step": WORKFLOW_STEPS[1], "percent": 15, "message": "Extracting text from documents."}
            for idx, file_path in enumerate(raw_docs):
                if job_abort_flags.get(job_id):
                    job_progress[job_id] = {"step": "Error", "percent": 100, "message": "Job aborted by user."}
                    shutil.rmtree(temp_dir)
                    return
                ext = os.path.splitext(file_path)[1].lower()
                if ext == '.pdf':
                    text = profile_creator.extract_text_from_pdf(file_path)
                elif ext in ['.docx', '.doc']:
                    text = profile_creator.extract_text_from_docx(file_path)
                elif ext == '.txt':
                    text = profile_creator.extract_text_from_txt(file_path)
                else:
                    text = ""
                if text.strip():
                    merged_content += f"\n\n=== Content from {os.path.basename(file_path)} ===\n\n{text.strip()}"
                    document_sources.append(os.path.basename(file_path))
            if not merged_content.strip():
                job_progress[job_id] = {"step": "Error", "percent": 100, "message": "No valid content found in any document."}
                shutil.rmtree(temp_dir)
                return
            job_progress[job_id] = {"step": WORKFLOW_STEPS[2], "percent": 25, "message": "Merging documents."}
            # Move progress update to just before OpenAI API call
            job_progress[job_id] = {"step": WORKFLOW_STEPS[3], "percent": 28, "message": "Generating AI-powered venture profile."}
            if job_abort_flags.get(job_id):
                job_progress[job_id] = {"step": "Error", "percent": 100, "message": "Job aborted by user."}
                shutil.rmtree(temp_dir)
                return
            profile = profile_creator.create_profile_from_text(merged_content)
            if profile:
                profile['metadata']['source_documents'] = document_sources
                profile['metadata']['document_count'] = len(document_sources)
            profile_id = profile.get('id', 'venture_profile')
            profile_path = os.path.join(profiles_dir, f'{profile_id}.json')
            with open(profile_path, 'w', encoding='utf-8') as f:
                json.dump(profile, f, indent=2)
            # --- Save o3 profile JSON and TXT to result_dir ---
            profile_creator.save_profiles([profile], result_dir)
        else:
            job_progress[job_id] = {"step": "Error", "percent": 100, "message": "No valid venture files provided."}
            shutil.rmtree(temp_dir)
            return
        # Configure matching system
        backend_data_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), 'data'))
        config = Config(data_dir=backend_data_dir)
        config.profiles_dir = profiles_dir
        config.results_dir = result_dir  # <-- set results_dir for this run
        client = get_openai_client()
        matcher = VentureMentorMatcher(config, client)
        # Progress: Loading mentor data
        job_progress[job_id] = {"step": WORKFLOW_STEPS[4], "percent": 30, "message": "Loading mentor data."}
        if job_abort_flags.get(job_id):
            job_progress[job_id] = {"step": "Error", "percent": 100, "message": "Job aborted by user."}
            shutil.rmtree(temp_dir)
            return
        # Step 2: Generating embeddings
        job_progress[job_id] = {"step": WORKFLOW_STEPS[5], "percent": 40, "message": "Generating embeddings."}
        if job_abort_flags.get(job_id):
            job_progress[job_id] = {"step": "Error", "percent": 100, "message": "Job aborted by user."}
            shutil.rmtree(temp_dir)
            return
        # Step 3: Computing similarities
        job_progress[job_id] = {"step": WORKFLOW_STEPS[6], "percent": 50, "message": "Computing semantic similarities."}
        if job_abort_flags.get(job_id):
            job_progress[job_id] = {"step": "Error", "percent": 100, "message": "Job aborted by user."}
            shutil.rmtree(temp_dir)
            return
        # Step 4: Clustering and ranking
        job_progress[job_id] = {"step": WORKFLOW_STEPS[7], "percent": 60, "message": "Clustering and ranking matches."}
        if job_abort_flags.get(job_id):
            job_progress[job_id] = {"step": "Error", "percent": 100, "message": "Job aborted by user."}
            shutil.rmtree(temp_dir)
            return
        # Step 5: AI-driven alignment scoring
        job_progress[job_id] = {"step": WORKFLOW_STEPS[8], "percent": 75, "message": "AI-driven alignment scoring."}
        if job_abort_flags.get(job_id):
            job_progress[job_id] = {"step": "Error", "percent": 100, "message": "Job aborted by user."}
            shutil.rmtree(temp_dir)
            return
        # Step 6: Generating dashboard and reports
        job_progress[job_id] = {"step": WORKFLOW_STEPS[9], "percent": 90, "message": "Generating dashboard and reports."}
        if job_abort_flags.get(job_id):
            job_progress[job_id] = {"step": "Error", "percent": 100, "message": "Job aborted by user."}
            shutil.rmtree(temp_dir)
            return
        semantic_df, alignment_df, dashboard_path = matcher.run_full_workflow(job_id=job_id)
        if semantic_df is None:
            job_progress[job_id] = {"step": "Error", "percent": 100, "message": "Matching workflow failed."}
            shutil.rmtree(temp_dir)
            return
        results = {
            'success': True,
            'total_matches': int(len(semantic_df)) if semantic_df is not None else 0,
            'ventures_count': int(semantic_df['venture_id'].nunique()) if semantic_df is not None else 0,
            'mentors_count': int(semantic_df['mentor_id'].nunique()) if semantic_df is not None else 0,
            'vim_matches': 0,
            'download_links': {}
        }
        if alignment_df is not None and not alignment_df.empty:
            results['vim_matches'] = int(alignment_df.get('vim_status', pd.Series([False])).sum())
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        result_dir = os.path.join(RESULTS_FOLDER, f'matching_results_{timestamp}')
        os.makedirs(result_dir, exist_ok=True)
        if os.path.exists(config.results_dir):
            for file in os.listdir(config.results_dir):
                src = os.path.join(config.results_dir, file)
                dst = os.path.join(result_dir, file)
                if os.path.isfile(src):
                    shutil.copy2(src, dst)
                    results['download_links'][file] = f'/api/download/{timestamp}/{file}'
        job_results[job_id] = results
        job_progress[job_id] = {"step": WORKFLOW_STEPS[10], "percent": 100, "message": "Complete!"}
        shutil.rmtree(temp_dir)
    except Exception as e:
        request_id = str(uuid.uuid4())[:8]
        logger.error(f"Workflow error [ID: {request_id}]: {e}", exc_info=True)
        sanitized_error = sanitize_error_message(e, request_id)
        job_progress[job_id] = {"step": "Error", "percent": 100, "message": sanitized_error}
        if os.path.exists(temp_dir):
            shutil.rmtree(temp_dir)
    finally:
        job_threads.pop(job_id, None)
        job_abort_flags.pop(job_id, None)

def validate_file_upload(file, max_size_mb=10):
    """
    Comprehensive file validation including extension, MIME type, and content verification.

    Args:
        file: FileStorage object from Flask
        max_size_mb: Maximum file size in megabytes

    Returns:
        tuple: (is_valid: bool, error_message: str, file_info: dict)
    """
    if not file or not file.filename:
        return False, "No file provided", {}

    filename = file.filename

    # Define allowed file types with their expected MIME types and magic bytes
    ALLOWED_FILE_TYPES = {
        '.json': {
            'mime_types': ['application/json', 'text/json', 'text/plain'],
            'magic_patterns': ['JSON', 'ASCII text']
        },
        '.pdf': {
            'mime_types': ['application/pdf'],
            'magic_patterns': ['PDF document']
        },
        '.docx': {
            'mime_types': ['application/vnd.openxmlformats-officedocument.wordprocessingml.document'],
            'magic_patterns': ['Microsoft Word 2007+', 'Zip archive']
        },
        '.doc': {
            'mime_types': ['application/msword'],
            'magic_patterns': ['Microsoft Office Document', 'Composite Document File']
        },
        '.txt': {
            'mime_types': ['text/plain'],
            'magic_patterns': ['ASCII text', 'UTF-8 Unicode text']
        },
        '.xlsx': {
            'mime_types': ['application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'],
            'magic_patterns': ['Microsoft Excel 2007+', 'Zip archive']
        },
        '.xls': {
            'mime_types': ['application/vnd.ms-excel'],
            'magic_patterns': ['Microsoft Office Document', 'Composite Document File']
        }
    }

    # Check file extension
    if '.' not in filename:
        return False, "File must have an extension", {}

    file_ext = os.path.splitext(filename)[1].lower()
    if file_ext not in ALLOWED_FILE_TYPES:
        return False, f"File extension '{file_ext}' is not allowed. Allowed types: {', '.join(ALLOWED_FILE_TYPES.keys())}", {}

    # Check filename for suspicious characters
    suspicious_chars = ['<', '>', '&', '"', "'", '%', ';', '(', ')', '+', 'script']
    if any(char in filename.lower() for char in suspicious_chars):
        return False, "Filename contains suspicious characters", {}

    # Check file size
    file.seek(0, os.SEEK_END)
    file_size = file.tell()
    file.seek(0)  # Reset file pointer

    max_size_bytes = max_size_mb * 1024 * 1024
    if file_size > max_size_bytes:
        return False, f"File size ({file_size / 1024 / 1024:.1f}MB) exceeds maximum allowed size ({max_size_mb}MB)", {}

    if file_size == 0:
        return False, "File is empty", {}

    # Read file content for validation
    try:
        file_content = file.read()
        file.seek(0)  # Reset file pointer
    except Exception as e:
        return False, f"Failed to read file content: {str(e)}", {}

    # Check MIME type using python-magic
    try:
        file_mime = magic.from_buffer(file_content, mime=True)
        file_type_desc = magic.from_buffer(file_content)
    except Exception as e:
        # Fallback to mimetypes if magic fails
        file_mime, _ = mimetypes.guess_type(filename)
        file_type_desc = "Unknown"
        logger.warning(f"Magic library failed, using fallback: {e}")

    # Validate MIME type
    expected_types = ALLOWED_FILE_TYPES[file_ext]
    if file_mime not in expected_types['mime_types']:
        return False, f"File MIME type '{file_mime}' doesn't match extension '{file_ext}'", {}

    # Additional content validation for specific file types
    if file_ext == '.json':
        try:
            json.loads(file_content.decode('utf-8'))
        except (json.JSONDecodeError, UnicodeDecodeError) as e:
            return False, f"Invalid JSON file: {str(e)}", {}

    elif file_ext == '.pdf':
        if not file_content.startswith(b'%PDF-'):
            return False, "Invalid PDF file format", {}

    # Check for executable content or scripts
    dangerous_patterns = [
        b'<script', b'javascript:', b'vbscript:', b'onclick=', b'onerror=',
        b'eval(', b'exec(', b'system(', b'shell_exec', b'<?php', b'<%',
        b'\x00', b'\xff\xfe', b'\xfe\xff'  # Null bytes and BOM that might indicate binary executables
    ]

    content_lower = file_content.lower()
    for pattern in dangerous_patterns:
        if pattern in content_lower:
            return False, "File contains potentially dangerous content", {}

    # File info for logging
    file_info = {
        'filename': filename,
        'extension': file_ext,
        'size_bytes': file_size,
        'size_mb': round(file_size / 1024 / 1024, 2),
        'mime_type': file_mime,
        'type_description': file_type_desc
    }

    return True, "File validation successful", file_info

def allowed_file(filename):
    """Legacy function for backward compatibility. Use validate_file_upload instead."""
    if not filename or '.' not in filename:
        return False
    ext = filename.rsplit('.', 1)[1].lower()
    legacy_extensions = {'json', 'xlsx', 'xls', 'pdf', 'docx', 'doc', 'txt'}
    return ext in legacy_extensions

def sanitize_error_message(error_msg, request_id=None):
    """
    Sanitize error messages to prevent information disclosure while maintaining usability.

    Args:
        error_msg: The original error message
        request_id: Optional request ID for tracking

    Returns:
        str: Sanitized error message safe for frontend display
    """
    # Common patterns that should be sanitized
    sensitive_patterns = [
        'file_path', 'directory', 'database', 'connection', 'api_key', 'secret',
        'password', 'token', 'credential', 'traceback', 'stacktrace',
        'internal', 'system', 'server', 'localhost', '127.0.0.1', 'admin'
    ]

    # Convert to string and lowercase for checking
    error_str = str(error_msg).lower()

    # Check if error contains sensitive information
    contains_sensitive = any(pattern in error_str for pattern in sensitive_patterns)

    # Map common error types to user-friendly messages
    error_mappings = {
        'permission': 'Access denied. Please check your permissions.',
        'not found': 'The requested resource could not be found.',
        'timeout': 'The request timed out. Please try again.',
        'connection': 'A connection error occurred. Please try again later.',
        'invalid': 'Invalid input provided. Please check your request.',
        'failed': 'The operation could not be completed. Please try again.',
        'error': 'An unexpected error occurred. Please contact support if the issue persists.'
    }

    # If contains sensitive info, return generic message
    if contains_sensitive or len(str(error_msg)) > 200:
        generic_msg = 'An error occurred while processing your request.'
        if request_id:
            generic_msg += f' Reference ID: {request_id}'
        return generic_msg

    # Try to map to user-friendly message
    for key, friendly_msg in error_mappings.items():
        if key in error_str:
            return friendly_msg

    # If short and doesn't contain sensitive info, return as-is but truncated
    return str(error_msg)[:100] + ('...' if len(str(error_msg)) > 100 else '')

def get_openai_client():
    """Get OpenAI client with API key from environment variable."""
    api_key = os.environ.get('OPENAI_API_KEY')
    if not api_key:
        raise ValueError("OPENAI_API_KEY environment variable is required but not set")
    return openai.OpenAI(api_key=api_key)

# HTML Templates
MAIN_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Venture-Mentor Matching System</title>
    <style>
        body {
            font-family: Arial, sans-serif;
            max-width: 1200px;
            margin: 0 auto;
            padding: 20px;
            background-color: #f5f5f5;
        }
        .header {
            background-color: #2c3e50;
            color: white;
            padding: 20px;
            border-radius: 8px;
            margin-bottom: 30px;
        }
        .card {
            background-color: white;
            padding: 20px;
            border-radius: 8px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
            margin-bottom: 20px;
        }
        .upload-area {
            border: 2px dashed #3498db;
            border-radius: 8px;
            padding: 40px;
            text-align: center;
            margin-bottom: 20px;
        }
        .btn {
            background-color: #3498db;
            color: white;
            padding: 12px 24px;
            border: none;
            border-radius: 4px;
            cursor: pointer;
            font-size: 16px;
        }
        .btn:hover {
            background-color: #2980b9;
        }
        .btn:disabled {
            background-color: #bdc3c7;
            cursor: not-allowed;
        }
        .progress {
            display: none;
            margin-top: 20px;
        }
        .progress-bar {
            width: 100%;
            height: 20px;
            background-color: #ecf0f1;
            border-radius: 10px;
            overflow: hidden;
        }
        .progress-fill {
            height: 100%;
            background-color: #3498db;
            width: 0%;
            transition: width 0.3s ease;
        }
        .progress-steps {
            margin-top: 20px;
            padding-left: 0;
            list-style: none;
        }
        .progress-steps li {
            margin-bottom: 8px;
            padding-left: 20px;
            position: relative;
        }
        .progress-steps li.active {
            font-weight: bold;
            color: #3498db;
        }
        .progress-steps li::before {
            content: '';
            position: absolute;
            left: 0;
            top: 6px;
            width: 10px;
            height: 10px;
            border-radius: 50%;
            background: #bdc3c7;
        }
        .progress-steps li.active::before {
            background: #3498db;
        }
        .results {
            display: none;
            margin-top: 20px;
        }
        .error {
            color: #e74c3c;
            background-color: #fadbd8;
            padding: 10px;
            border-radius: 4px;
            margin-top: 10px;
        }
        .success {
            color: #27ae60;
            background-color: #d5f4e6;
            padding: 10px;
            border-radius: 4px;
            margin-top: 10px;
        }
        .file-info {
            background-color: #ecf0f1;
            padding: 10px;
            border-radius: 4px;
            margin: 10px 0;
        }
    </style>
</head>
<body>
    <div class="header">
        <h1>🚀 Venture-Mentor Matching System</h1>
        <p>Upload venture profile documents (<b>.docx, .doc, .pdf, .txt, .json</b>) to generate AI-powered matching recommendations. Mentor data is managed in the backend.</p>
    </div>

    <div class="card">
        <h2>📁 File Upload</h2>
        <form id="uploadForm" enctype="multipart/form-data">
            <div class="upload-area">
                <h3>Upload Venture Profile Documents</h3>
                <p>Select one or more files: <b>.docx, .doc, .pdf, .txt, .json</b></p>
                <input type="file" id="ventureFiles" name="venture_files" multiple accept=".docx,.doc,.pdf,.txt,.json" required>
            </div>
            <button type="submit" class="btn" id="submitBtn">🔍 Start Matching Process</button>
        </form>
        <button class="btn" id="stopBtn" style="display:none;background-color:#e74c3c;">🛑 Stop</button>
        <div class="progress" id="progress">
            <h3>Processing...</h3>
            <div class="progress-bar">
                <div class="progress-fill" id="progressFill"></div>
            </div>
            <ul class="progress-steps" id="progressSteps"></ul>
            <p id="progressText">Initializing...</p>
        </div>
        <div id="messages"></div>
    </div>

    <div class="card results" id="results">
        <h2>📊 Results</h2>
        <div id="resultsContent"></div>
    </div>

    <script>
        const WORKFLOW_STEPS = [
            "Uploading files",
            "Extracting text from documents",
            "Merging documents",
            "Generating AI-powered venture profile",
            "Loading mentor data",
            "Generating embeddings",
            "Computing semantic similarities",
            "Clustering and ranking matches",
            "AI-driven alignment scoring",
            "Generating dashboard and reports",
            "Complete"
        ];
        function renderProgressSteps(currentStep) {
            const stepsList = document.getElementById('progressSteps');
            stepsList.innerHTML = '';
            WORKFLOW_STEPS.forEach((step, idx) => {
                const li = document.createElement('li');
                li.textContent = step;
                if (step === currentStep) {
                    li.classList.add('active');
                }
                stepsList.appendChild(li);
            });
        }
        document.getElementById('uploadForm').addEventListener('submit', async function(e) {
            e.preventDefault();
            const submitBtn = document.getElementById('submitBtn');
            const stopBtn = document.getElementById('stopBtn');
            const progress = document.getElementById('progress');
            const results = document.getElementById('results');
            const messages = document.getElementById('messages');
            // Reset UI
            submitBtn.disabled = true;
            stopBtn.style.display = 'inline-block';
            stopBtn.disabled = false;
            progress.style.display = 'block';
            results.style.display = 'none';
            messages.innerHTML = '';
            document.getElementById('progressFill').style.width = '0%';
            document.getElementById('progressText').textContent = 'Initializing...';
            renderProgressSteps('Uploading files');
            const formData = new FormData();
            const ventureFiles = document.getElementById('ventureFiles').files;
            for (let i = 0; i < ventureFiles.length; i++) {
                formData.append('venture_files', ventureFiles[i]);
            }
            try {
                const response = await fetch('/api/match', {
                    method: 'POST',
                    body: formData
                });
                const result = await response.json();
                if (result.job_id) {
                    pollProgress(result.job_id);
                    window.currentJobId = result.job_id;
                } else if (result.success === false) {
                    showError(result.error || 'An error occurred during processing');
                    submitBtn.disabled = false;
                    stopBtn.style.display = 'none';
                    progress.style.display = 'none';
                }
            } catch (error) {
                showError('Network error: ' + error.message);
                submitBtn.disabled = false;
                stopBtn.style.display = 'none';
                progress.style.display = 'none';
            }
        });
        document.getElementById('stopBtn').addEventListener('click', async function() {
            const stopBtn = document.getElementById('stopBtn');
            stopBtn.disabled = true;
            if (window.currentJobId) {
                try {
                    await fetch(`/api/abort/${window.currentJobId}`, { method: 'POST' });
                } catch (e) {}
            }
        });
        function pollProgress(jobId) {
            const progress = document.getElementById('progress');
            const progressFill = document.getElementById('progressFill');
            const progressText = document.getElementById('progressText');
            const submitBtn = document.getElementById('submitBtn');
            const stopBtn = document.getElementById('stopBtn');
            const results = document.getElementById('results');
            const messages = document.getElementById('messages');
            const stepsList = document.getElementById('progressSteps');
            stopBtn.style.display = 'inline-block';
            stopBtn.disabled = false;
            let pollInterval = setInterval(async function() {
                try {
                    const resp = await fetch(`/progress/${jobId}`);
                    const data = await resp.json();
                    progressFill.style.width = data.percent + '%';
                    progressText.textContent = data.message;
                    renderProgressSteps(data.step);
                    if (data.step === 'Error') {
                        showError(data.message || 'An error occurred during processing');
                        submitBtn.disabled = false;
                        stopBtn.style.display = 'none';
                        progress.style.display = 'none';
                        clearInterval(pollInterval);
                    } else if (data.complete) {
                        progressFill.style.width = '100%';
                        progressText.textContent = 'Complete!';
                        showResults(data.results);
                        submitBtn.disabled = false;
                        stopBtn.style.display = 'none';
                        progress.style.display = 'none';
                        clearInterval(pollInterval);
                    }
                } catch (err) {
                    showError('Error polling progress: ' + err.message);
                    submitBtn.disabled = false;
                    stopBtn.style.display = 'none';
                    progress.style.display = 'none';
                    clearInterval(pollInterval);
                }
            }, 2000);
        }
        function showError(message) {
            const messages = document.getElementById('messages');
            messages.innerHTML = '<div class="error">❌ ' + message + '</div>';
        }
        function showSuccess(message) {
            const messages = document.getElementById('messages');
            messages.innerHTML = '<div class="success">✅ ' + message + '</div>';
        }
        function showResults(result) {
            const results = document.getElementById('results');
            const content = document.getElementById('resultsContent');
            let html = '<h3>📈 Matching Summary</h3>';
            html += '<div class="file-info">';
            html += '<p><strong>Total Matches:</strong> ' + (result.total_matches || 0) + '</p>';
            html += '<p><strong>Ventures Processed:</strong> ' + (result.ventures_count || 0) + '</p>';
            html += '<p><strong>Mentors Available:</strong> ' + (result.mentors_count || 0) + '</p>';
            html += '<p><strong>VIM Matches:</strong> ' + (result.vim_matches || 0) + '</p>';
            html += '</div>';
            if (result.download_links) {
                html += '<h3>📥 Download Results</h3>';
                for (const [name, url] of Object.entries(result.download_links)) {
                    html += '<p><a href="' + url + '" class="btn" download>📄 ' + name + '</a></p>';
                }
            }
            content.innerHTML = html;
            results.style.display = 'block';
            showSuccess('Matching process completed successfully!');
        }
    </script>
</body>
</html>
"""

@app.route('/')
def index():
    """Main page."""
    return render_template_string(MAIN_TEMPLATE)

@app.route('/api/match', methods=['POST'])
def match_ventures():
    """Process venture-mentor matching."""
    try:
        # Check if files are present
        if 'venture_files' not in request.files:
            return jsonify({'success': False, 'error': 'Missing required files'})
        venture_files = request.files.getlist('venture_files')
        if not venture_files:
            return jsonify({'success': False, 'error': 'No files selected'})
        # Enhanced file validation
        raw_docs = []
        json_profiles = []
        temp_dir = tempfile.mkdtemp()
        validated_files = []

        # Validate each file with comprehensive security checks
        for file in venture_files:
            is_valid, error_msg, file_info = validate_file_upload(file, max_size_mb=10)

            if not is_valid:
                shutil.rmtree(temp_dir)
                logger.warning(f"File validation failed for {file.filename}: {error_msg}")
                return jsonify({'success': False, 'error': f'File validation failed: {error_msg}'})

            # Log successful validation
            logger.info(f"File validated successfully: {file_info}")

            # Save the validated file
            safe_filename = secure_filename(file.filename)
            file_path = os.path.join(temp_dir, safe_filename)

            try:
                file.save(file_path)
            except Exception as e:
                shutil.rmtree(temp_dir)
                logger.error(f"Failed to save file {safe_filename}: {e}")
                return jsonify({'success': False, 'error': f'Failed to save file: {safe_filename}'})

            # Categorize file type
            ext = file_info['extension']
            if ext == '.json':
                json_profiles.append(file_path)
            else:
                raw_docs.append(file_path)

            validated_files.append(file_info)
        if json_profiles and raw_docs:
            shutil.rmtree(temp_dir)
            return jsonify({'success': False, 'error': 'Please upload either JSON profiles or raw documents, not both.'})
        # Start background job
        job_id = str(uuid.uuid4())
        job_progress[job_id] = {"step": WORKFLOW_STEPS[0], "percent": 0, "message": "Job started."}
        thread = Thread(target=run_workflow_background, args=(job_id, temp_dir, raw_docs, json_profiles))
        job_threads[job_id] = thread
        job_abort_flags[job_id] = False
        thread.start()
        return jsonify({'job_id': job_id})
    except Exception as e:
        request_id = str(uuid.uuid4())[:8]
        logger.error(f"Error in matching process [ID: {request_id}]: {e}", exc_info=True)
        sanitized_error = sanitize_error_message(e, request_id)
        return jsonify({'success': False, 'error': sanitized_error})

@app.route('/progress/<job_id>')
def get_progress(job_id):
    progress = job_progress.get(job_id, None)
    if not progress:
        return jsonify({'step': 'Unknown', 'percent': 0, 'message': 'No such job.'})
    # If job is complete and results are available, include a flag
    is_complete = progress['step'] == WORKFLOW_STEPS[10] or progress['step'] == 'Error'
    return jsonify({**progress, 'complete': is_complete, 'results': job_results.get(job_id) if is_complete else None})

@app.route('/api/abort/<job_id>', methods=['POST'])
def abort_job(job_id):
    if job_id in job_abort_flags:
        job_abort_flags[job_id] = True
        return jsonify({'success': True, 'message': 'Job abort requested.'})
    else:
        return jsonify({'success': False, 'error': 'Job not found.'}), 404

@app.route('/api/download/<timestamp>/<filename>')
def download_file(timestamp, filename):
    """Download result files."""
    try:
        file_path = os.path.join(RESULTS_FOLDER, f'matching_results_{timestamp}', filename)
        if os.path.exists(file_path):
            return send_file(file_path, as_attachment=True)
        else:
            return jsonify({'error': 'File not found'}), 404
    except Exception as e:
        request_id = str(uuid.uuid4())[:8]
        logger.error(f"Error downloading file [ID: {request_id}]: {e}")
        sanitized_error = sanitize_error_message(e, request_id)
        return jsonify({'error': sanitized_error}), 500

@app.route('/api/health')
def health_check():
    """Health check endpoint."""
    return jsonify({'status': 'healthy', 'timestamp': datetime.now().isoformat()})

@app.route('/health')
def health_check_root():
    """Health check endpoint for AWS ALB compatibility."""
    return health_check()

if __name__ == '__main__':
    import sys
    import argparse
    import tempfile
    import shutil
    from venture_matching.profile_creator_pro import EnhancedVentureProfileCreator
    from venture_matching.data_loader import load_venture_profiles
    from venture_matching.workflow import VentureMentorMatcher
    
    # Check for required environment variables
    required_db_vars = ['DB_HOST', 'DB_NAME', 'DB_PORT', 'DB_USER', 'DB_PASS']
    required_api_vars = ['OPENAI_API_KEY']

    missing_db_vars = [var for var in required_db_vars if not os.environ.get(var)]
    missing_api_vars = [var for var in required_api_vars if not os.environ.get(var)]

    if missing_db_vars:
        logger.warning(f"[STARTUP] Missing required DB environment variables: {', '.join(missing_db_vars)}")
    else:
        logger.info("[STARTUP] All required DB environment variables are set.")

    if missing_api_vars:
        logger.error(f"[STARTUP] Missing required API environment variables: {', '.join(missing_api_vars)}")
        logger.error("[STARTUP] Application cannot start without OPENAI_API_KEY")
        sys.exit(1)
    else:
        logger.info("[STARTUP] All required API environment variables are set.")

    host = os.environ.get('FLASK_RUN_HOST', '0.0.0.0')
    port = int(os.environ.get('FLASK_RUN_PORT', 8000))
    logger.info(f"[STARTUP] About to run Flask app on host={host}, port={port}")
    try:
        app.run(host=host, port=port)
    except Exception as e:
        logger.exception(f"[ERROR] Flask app failed to start: {e}")
        sys.exit(1)

