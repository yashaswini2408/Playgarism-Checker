import os, requests
from dotenv import load_dotenv
load_dotenv()

# Accessing the keys from .env file
API_KEY = os.getenv("GOOGLE_API_KEY") 
CX = os.getenv("GOOGLE_CX_ID")

def check_web_sources(snippet, num_results=3):
    """Search the web for similar content using Google Custom Search, returning links and snippets."""
    if not (API_KEY and CX):
        return [("❌ Missing Google Search API or CX key. Cannot check web sources.", "")]
    try:
        r = requests.get(
            "https://www.googleapis.com/customsearch/v1",
            params={"key": API_KEY, "cx": CX, "q": snippet[:300]},
            timeout=10,
        )
        r.raise_for_status()
        items = r.json().get("items", [])
        
        # FIX: Extract both link and snippet
        results = []
        for i in items[:num_results]:
            results.append((i["link"], i.get("snippet", ""))) 
            
        return results or [("No web matches found.", "")]
    except Exception as e:
        return [(f"Search error: {e}", "")]