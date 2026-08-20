# OpenLMS - Plagiarism & AI Detector

A Flask-based Learning Management System (LMS) that lets teachers create assignments and students upload submissions. It automatically checks for plagiarism (document-to-document and web-based) and AI-generated content using the Google Gemini API.

## Features

- **Student Dashboard** — View assignments, upload PDF/TXT submissions
- **Teacher Dashboard** — Create assignments, manage resources/announcements
- **Plagiarism Detection** — Compares submissions against each other using TF-IDF cosine similarity and Jaccard coefficient
- **Web Plagiarism Check** — Uses Google Custom Search API to find matching web sources
- **AI Detection** — Uses Google Gemini API to estimate AI-generated content likelihood
- **Resource Manager** — Teachers can post announcements and textbook links

## Tech Stack

- **Backend:** Python, Flask
- **AI Detection:** Google Gemini API (`google-generativeai`)
- **Web Search:** Google Custom Search API
- **NLP:** scikit-learn (TF-IDF, cosine similarity)
- **Frontend:** HTML, Bootstrap 5

## Project Structure

```
mini-project/
├── app.py                      # Main Flask application
├── ai_checker.py               # Gemini AI detection module
├── webchecker.py               # Google Custom Search web checker
├── detector.py                 # Standalone file analysis utility
├── requirements.txt            # Python dependencies
├── .env.example                # API key template (rename to .env)
├── .gitignore
├── data/
│   ├── assignments.json        # Stored assignments
│   ├── resources.json          # Announcements & textbook links
│   └── student_submissions.json # Submission records
├── templates/
│   ├── login.html
│   ├── student_dashboard.html
│   ├── teacher_dashboard.html
│   ├── create_assignment.html
│   ├── manage_resources.html
│   ├── report.html
│   └── teacher_report_view.html
└── uploads/                    # Uploaded student files (auto-created)
```

## Setup & Run

### 1. Clone the repository
```bash
git clone https://github.com/YOUR_USERNAME/mini-project.git
cd mini-project
```

### 2. Create and activate a virtual environment
```bash
python -m venv venv

# Windows
venv\Scripts\activate

# macOS / Linux
source venv/bin/activate
```

### 3. Install dependencies
```bash
pip install -r requirements.txt
```

### 4. Set up your API keys
```bash
# Copy the example file and fill in your keys
cp .env.example .env
```
Edit `.env` with your keys:
- `GOOGLE_API_KEY` — from https://aistudio.google.com/app/apikey
- `GOOGLE_CX_ID` — from https://programmablesearchengine.google.com/
- `SECRET_KEY` — any long random string

### 5. Run the app
```bash
python app.py
```

### 6. Open in browser
Go to: http://127.0.0.1:5000

## Usage

- **Login as Teacher** → Create assignments, manage resources, view plagiarism reports
- **Login as Student** → View assignments, upload PDF or TXT files for checking
