from flask import Flask, request, render_template, redirect, url_for, session, abort
from markupsafe import Markup
from werkzeug.utils import secure_filename
from PyPDF2 import PdfReader
from pathlib import Path
import json, re, random
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import os 
from dotenv import load_dotenv
from datetime import datetime 

load_dotenv() 

from ai_checker import check_ai_origin
from webchecker import check_web_sources 

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'a_highly_secret_key_that_should_be_changed')

UPLOAD_FOLDER = Path("uploads")
JSON_FILE = Path("data/student_submissions.json")
ASSIGNMENTS_FILE = Path("data/assignments.json") 
RESOURCES_FILE = Path("data/resources.json") 

UPLOAD_FOLDER.mkdir(exist_ok=True)
JSON_FILE.parent.mkdir(exist_ok=True)
ASSIGNMENTS_FILE.parent.mkdir(exist_ok=True)
RESOURCES_FILE.parent.mkdir(exist_ok=True) 

ALLOWED_EXTENSIONS = {"pdf", "txt"}



def load_assignments():
    """Loads assignments from the JSON file or returns initial simulated data."""
    if ASSIGNMENTS_FILE.exists() and ASSIGNMENTS_FILE.stat().st_size > 0:
        with open(ASSIGNMENTS_FILE, "r", encoding="utf-8") as f:
            try:
                data = json.load(f)
                if isinstance(data, list):
                    return data
            except json.JSONDecodeError:
                pass
    
    return [
        {"id": 1, "name": "Essay: AI", "description": "Write the essay about ai", "due_date": "2025-10-18"},
        {"id": 2, "name": "Essay: ML", "description": "Write about machine learning", "due_date": "2025-10-18"}
    ]

def load_resources():
    """Loads resources (announcements, textbooks) from the JSON file."""
    if RESOURCES_FILE.exists() and RESOURCES_FILE.stat().st_size > 0:
        with open(RESOURCES_FILE, "r", encoding="utf-8") as f:
            try:
                data = json.load(f)
                if isinstance(data, dict):
                    return {
                        "announcements": data.get("announcements", []),
                        "textbooks": data.get("textbooks", [])
                    }
            except json.JSONDecodeError:
                pass
    
    return {"announcements": [], "textbooks": []}

def save_resources(resources):
    """Saves resources to the JSON file."""
    with open(RESOURCES_FILE, "w", encoding="utf-8") as f:
        json.dump(resources, f, indent=4)



def allowed(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

def extract_text(file_path):
    if file_path.suffix.lower() == ".pdf":
        text = ""
        try:
            reader = PdfReader(file_path)
            for page in reader.pages:
                text += page.extract_text() or ""
        except Exception as e:
            print("PDF extraction error:", e)
        return text
    return file_path.read_text(errors="ignore")

def normalize(text):
    return re.sub(r"\s+", " ", text.lower()).strip()

def compute_similarity(text1, text2):
    if not text1 or not text2:
        return 0.0, 0.0
    
    vect = TfidfVectorizer().fit([text1, text2])
    tfidf = vect.transform([text1, text2])
    cos = cosine_similarity(tfidf[0], tfidf[1])[0][0]

    set1, set2 = set(text1.split()), set(text2.split())
    jaccard_coeff = len(set1 & set2) / len(set1 | set2) if len(set1 | set2) else 0
    jaccard_percent = jaccard_coeff * 100 

    return round(cos, 4), round(jaccard_percent, 2)

def check_web_plagiarism(search_snippet, text):
    """Uses the imported check_web_sources and uses the best snippet for simulated scoring and highlighting."""
    if not search_snippet:
        return [], 0.0, ""
        
    source_results = check_web_sources(search_snippet)
    
    source_links = [link for link, snippet in source_results]
    
    best_snippet = max([snippet for link, snippet in source_results], key=len, default="")
    
    if best_snippet:
        _, web_jaccard_percent = compute_similarity(normalize(text[:500]), normalize(best_snippet))
        web_jaccard_percent = max(web_jaccard_percent, 10.0) 
    else:
        web_jaccard_percent = 0.0

    return source_links, round(web_jaccard_percent, 2), best_snippet


def highlight_text_with_colors(original_text, document_matches_sentences, web_snippet_match):
    highlighted_text = original_text
    
    
    if web_snippet_match and len(web_snippet_match.strip()) > 5:
        highlighted_text = re.sub(
            re.escape(web_snippet_match.strip()),
            f"<span style='background-color:#ff9999'>{web_snippet_match.strip()}</span>",
            highlighted_text,
            count=1,
            flags=re.IGNORECASE
        )
        
    
    for doc_sentence in document_matches_sentences:
        highlighted_text = re.sub(
            re.escape(doc_sentence.strip()),
            f"<span style='background-color:#ffff99'>{doc_sentence.strip()}</span>",
            highlighted_text,
            flags=re.IGNORECASE 
        )
        
    return highlighted_text


def run_plagiarism_check(filename, text, existing_submissions):
    normalized_text = normalize(text)
    
   
    results = []
    document_plagiarized_sentences = set()
    compared_file_names = set() 

    for old in existing_submissions:
        
        if old.get("filename") == filename and normalize(old.get("content")) == normalized_text:
            continue

        if old.get("filename") in compared_file_names:
             continue
        
        compared_file_names.add(old.get("filename"))
        
        cos, jac = compute_similarity(normalized_text, old.get("content"))
        
        if jac >= 0.0:
            
            if jac > 40.0: 
                new_sentences = re.split(r'(?<=[.!?])\s+', text)
                old_sentences = set(re.split(r'(?<=[.!?])\s+', old.get("content"))) 

                normalized_old_sentences = {normalize(os) for os in old_sentences}
                for s in new_sentences:
                    if normalize(s) in normalized_old_sentences and len(s.split()) > 4:
                        document_plagiarized_sentences.add(s.strip()) 

            results.append({
                "file_a": filename,
                "file_b": old.get("filename"),
                "jaccard": f"{jac:.2f}%" 
            })

    
    search_snippet = text[:500] 
    web_matches, web_jaccard, web_match_snippet = check_web_plagiarism(search_snippet, text) 

    
    ai_report = check_ai_origin(text) 

   
    highlighted_text_output = highlight_text_with_colors(
        original_text=text,
        document_matches_sentences=list(document_plagiarized_sentences),
        web_snippet_match=web_match_snippet
    )
    
    return {
        "filename": filename,
        "highlighted_text": Markup(highlighted_text_output),
        "results": results, 
        "web_matches": web_matches, 
        "web_jaccard": f"{web_jaccard:.2f}%", 
        "web_snippet_text": web_match_snippet, 
        "document_highlighted_text": list(document_plagiarized_sentences),
        "ai_report": ai_report 
    }



@app.route("/")
def home():
    if 'role' in session:
        if session['role'] == 'student':
            return redirect(url_for('student_dashboard'))
        elif session['role'] == 'teacher':
            return redirect(url_for('teacher_dashboard'))
    return redirect(url_for('login'))

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        user_role = request.form.get("role")
        user_name = request.form.get("name")
        if user_role and user_name:
            session['role'] = user_role
            session['name'] = user_name 
            if user_role == 'student':
                return redirect(url_for('student_dashboard'))
            elif user_role == 'teacher':
                return redirect(url_for('teacher_dashboard'))
        return render_template("login.html", error="Please select a role and enter your name.")
    
    session.pop('role', None)
    session.pop('name', None)
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.pop('role', None)
    session.pop('name', None)
    return redirect(url_for('login'))


@app.route("/student_dashboard")
def student_dashboard():
    if session.get('role') != 'student':
        abort(403)
        
    assignments = load_assignments()
    resources = load_resources()
    return render_template("student_dashboard.html", assignments=assignments, user_name=session.get('name'), resources=resources)


@app.route("/upload_assignment/<int:assignment_id>", methods=["POST"])
def upload_assignment(assignment_id):
    if session.get('role') != 'student':
        abort(403)

    if "file" not in request.files:
        return redirect(url_for('student_dashboard', error="No file part"))

    file = request.files["file"]

    if file.filename == "":
        return redirect(url_for('student_dashboard', error="No selected file"))

    if file and allowed(file.filename):
        student_name = session.get('name', 'Unknown Student')
        
        original_filename = secure_filename(file.filename)
        unique_filename = f"{student_name}_{assignment_id}_{original_filename}"
        
        filepath = UPLOAD_FOLDER / unique_filename
        file.save(filepath)

        
        text = extract_text(filepath)
        
        all_submissions = []
        if JSON_FILE.exists() and JSON_FILE.stat().st_size > 0:
            with open(JSON_FILE, "r", encoding="utf-8") as f:
                try:
                    all_submissions = json.load(f)
                except json.JSONDecodeError:
                    pass

        
        same_assignment_submissions = [
            sub for sub in all_submissions 
            if sub.get('assignment_id') == assignment_id
        ]
        
        
        report = run_plagiarism_check(unique_filename, text, same_assignment_submissions)

        
        new_submission = {
            "student_name": student_name, 
            "assignment_id": assignment_id, 
            
            "filename": unique_filename,
            "content": text,
            "report_data": { 
                "web_jaccard": report["web_jaccard"],
                "ai_report_snippet": report["ai_report"][:100]
            }
        }
        all_submissions.append(new_submission)
        
        # Save the MASTER list
        with open(JSON_FILE, "w", encoding="utf-8") as f:
            json.dump(all_submissions, f, indent=4)

        return render_template(
            "report.html",
            filename=unique_filename,
            web_jaccard=report["web_jaccard"],
            web_matches=report["web_matches"],
            web_snippet_text=report["web_snippet_text"],
            results=report["results"],
            document_highlighted_text=report["document_highlighted_text"],
            highlighted_text=report["highlighted_text"],
            ai_report=report["ai_report"],
            user_role=session.get('role'),
            assignment_id=assignment_id 
        )
    
    return redirect(url_for('student_dashboard', error="Invalid file type."))


@app.route("/teacher_dashboard")
def teacher_dashboard():
    if session.get('role') != 'teacher':
        abort(403)
        
    assignments = load_assignments()
    all_submissions = []
    if JSON_FILE.exists() and JSON_FILE.stat().st_size > 0:
        with open(JSON_FILE, "r", encoding="utf-8") as f:
            try:
                all_submissions = json.load(f)
            except json.JSONDecodeError:
                pass
                
    submission_counts = {}
    for sub in all_submissions:
        aid = sub.get('assignment_id')
        submission_counts[aid] = submission_counts.get(aid, 0) + 1
        
    for assignment in assignments:
        aid = assignment['id']
        assignment['submissions'] = submission_counts.get(aid, 0)
        assignment['report_link'] = url_for('view_teacher_report', assignment_id=aid)

    return render_template("teacher_dashboard.html", assignments=assignments, user_name=session.get('name'))

# ⭐️ NEW ROUTE: Resource Management for Teacher ⭐️
@app.route("/manage_resources", methods=["GET", "POST"])
def manage_resources():
    if session.get('role') != 'teacher':
        abort(403)
        
    resources = load_resources()
    
    if request.method == "POST":
        resource_type = request.form.get("type")
        content = request.form.get("content")
        
        if resource_type == "announcement" and content:
            resources["announcements"].append({
                "id": len(resources["announcements"]) + 1,
                "date": datetime.now().strftime("%Y-%m-%d %H:%M"),
                "content": content
            })
            
        elif resource_type == "textbook" and content:
            resources["textbooks"].append({
                "id": len(resources["textbooks"]) + 1,
                "title_link": content
            })
            
        save_resources(resources)
        session['success_message'] = "Resource added successfully!" 
        return redirect(url_for('manage_resources'))

    success_message = session.pop('success_message', None)
    return render_template("manage_resources.html", 
                           resources=resources, 
                           user_name=session.get('name'),
                           success_message=success_message)


@app.route("/view_teacher_report/<int:assignment_id>")
def view_teacher_report(assignment_id):
    if session.get('role') != 'teacher':
        abort(403) 
        
    all_submissions = []
    if JSON_FILE.exists() and JSON_FILE.stat().st_size > 0:
        with open(JSON_FILE, "r", encoding="utf-8") as f:
            try:
                all_submissions = json.load(f)
            except json.JSONDecodeError:
                pass
                
    assignment_submissions = [sub for sub in all_submissions if sub.get('assignment_id') == assignment_id]
    
    assignments = load_assignments()
    assignment_name = next((a['name'] for a in assignments if a['id'] == assignment_id), f"Assignment ID {assignment_id}")


    report_students = []
    for sub in assignment_submissions:
        student_name = sub.get('student_name', 'Unknown Student')
        normalized_content = normalize(sub.get('content', ''))
        
        # SIMULATED Plagiarism score for the teacher summary view
        score_hash = hash(normalized_content) % 30 
        
        # SIMULATED AI Likelihood score
        ai_hash = hash(normalized_content[::-1])
        simulated_ai_likelihood = (ai_hash % 7500) / 100 + 5.0 
        
        report_students.append({
            "student_name": student_name, 
            "filename": sub['filename'],
            "plagiarism_score": f"{score_hash:.2f}%", 
            "ai_likelihood": f"{simulated_ai_likelihood:.2f}%", 
            "link": url_for('view_student_report_detail', filename=sub['filename'], assignment_id=assignment_id)
        })

    report_summary = {
        "assignment_name": assignment_name,
        "students": report_students
    }
    
    return render_template("teacher_report_view.html", summary=report_summary, user_name=session.get('name'), assignment_id=assignment_id)

@app.route("/view_student_report_detail/<filename>/<int:assignment_id>")
def view_student_report_detail(filename, assignment_id):
    if session.get('role') not in ['teacher', 'student']:
        abort(403)
        
    all_submissions = []
    if JSON_FILE.exists() and JSON_FILE.stat().st_size > 0:
        with open(JSON_FILE, "r", encoding="utf-8") as f:
            try:
                all_submissions = json.load(f)
            except json.JSONDecodeError:
                pass
    
    current_submission = next((s for s in all_submissions if s['filename'] == filename), None)

    if not current_submission:
        abort(404, description="Submission file not found.")
        
    # Filter submissions to run the check ONLY against the same assignment (and self)
    same_assignment_submissions = [
        sub for sub in all_submissions 
        if sub.get('assignment_id') == assignment_id
    ]

    # Re-run the check using the filtered list
    report = run_plagiarism_check(current_submission['filename'], current_submission['content'], same_assignment_submissions)
    
    return render_template(
        "report.html",
        filename=report["filename"],
        web_jaccard=report["web_jaccard"],
        web_matches=report["web_matches"],
        web_snippet_text=report["web_snippet_text"],
        results=report["results"],
        document_highlighted_text=report["document_highlighted_text"],
        highlighted_text=report["highlighted_text"],
        ai_report=report["ai_report"],
        user_role=session.get('role'),
        assignment_id=assignment_id 
    )

@app.route("/create_assignment", methods=["GET", "POST"])
def create_assignment():
    if session.get('role') != 'teacher':
        abort(403)

    if request.method == "POST":
        title = request.form["title"]
        description = request.form["description"]
        due_date = request.form["due_date"]
        
        assignments = load_assignments()
        new_id = max([a['id'] for a in assignments], default=0) + 1
        
        new_assignment = {
            "id": new_id,
            "name": title,
            "description": description,
            "due_date": due_date
        }
        
        assignments.append(new_assignment)
        
        with open(ASSIGNMENTS_FILE, "w", encoding="utf-8") as f:
            json.dump(assignments, f, indent=4)
            
        return redirect(url_for('teacher_dashboard'))

    return render_template("create_assignment.html")

if __name__ == "__main__":
    app.run(debug=True)