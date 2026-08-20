import re
from pathlib import Path
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from PyPDF2 import PdfReader

def extract_text_from_pdf(path):
    txt = []
    try:
        for page in PdfReader(path).pages:
            if (t := page.extract_text()):
                txt.append(t)
    except Exception:
        pass
    return "\n".join(txt)

def normalize(text): 
    return re.sub(r"\s+", " ", text.lower()).strip()

def analyze_files(paths):
    docs, names = [], []
    for p in paths:
        t = extract_text_from_pdf(p) if p.endswith(".pdf") else Path(p).read_text(errors="ignore")
        docs.append(normalize(t))
        names.append(Path(p).name)
    tfidf = TfidfVectorizer(stop_words="english").fit_transform(docs)
    cos = cosine_similarity(tfidf).tolist()
    pairs=[]
    for i in range(len(names)):
        for j in range(i+1,len(names)):
            pairs.append({"a":names[i],"b":names[j],"tfidf":round(cos[i][j],4),"jaccard":round(cos[i][j],4)})
    return {"files":names,"pairs":pairs}