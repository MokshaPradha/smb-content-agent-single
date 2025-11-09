# backend/main.py
import os, re, time
from typing import List, Literal, Dict, Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from dotenv import load_dotenv
from bs4 import BeautifulSoup
import requests

from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity

# NOTE: your project used `from google import genai`
# The package name for pip might be `google-genai` or similar. See README if pip install fails.
try:
    from google import genai
except Exception:
    genai = None

load_dotenv()
API_KEY = os.getenv("GEMINI_API_KEY")
if not API_KEY:
    # we do not immediately crash here to make local dev easier; raise a helpful error later if used
    print("Warning: GEMINI_API_KEY missing in environment - LLM calls will fail until set.")

if genai and API_KEY:
    client = genai.Client(api_key=API_KEY)
else:
    client = None

# Embeddings
embed_model = SentenceTransformer("all-MiniLM-L6-v2")


app = FastAPI(title="SMB Content Repurposing Agent API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], allow_credentials=True,
    allow_methods=["*"], allow_headers=["*"],
)


Platform = Literal["linkedin", "instagram", "facebook", "youtube"]
Tone = Literal["professional", "casual", "promotional", "formal"]


class ContentRequest(BaseModel):
    blog_url: str
    platforms: List[Platform] = ["linkedin", "instagram", "youtube"]
    tone: Tone = "professional"


class GeneratedOutput(BaseModel):
    platform: Platform
    draft: str
    validation: Dict[str, Any]
    used_chunks: List[int]


class ContentResponse(BaseModel):
    blog_url: str
    tone: Tone
    outputs: List[GeneratedOutput]
    processing_time_ms: int


def fetch_blog(url: str) -> str:
    try:
        r = requests.get(url, timeout=20)
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "html.parser")

        paragraphs = soup.find_all("p")
        text = "\n".join(p.get_text(" ", strip=True) for p in paragraphs)

        if not text.strip():
            raise Exception("No readable text found.")

        return text.strip()

    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Error fetching blog: {e}")

def chunk_text(text: str, max_chars=900) -> List[str]:
    sentences = re.split(r"(?<=[.!?])\s+", text)
    chunks, cur = [], ""

    for s in sentences:
        if len(cur) + len(s) <= max_chars:
            cur += (" " if cur else "") + s
        else:
            chunks.append(cur)
            cur = s

    if cur:
        chunks.append(cur)

    return [c.strip() for c in chunks if len(c.split()) > 12][:15]


def embed_chunks(chunks: List[str]):
    return embed_model.encode(chunks)


def retrieve_best_chunks(chunks, embeddings, goal: str, k=4):
    q = embed_model.encode([goal])
    sims = cosine_similarity(q, embeddings)[0]

    idxs = sims.argsort()[::-1][:k]

    return [{"id": int(i), "text": chunks[i]} for i in idxs]


def get_rules(platform: Platform, tone: Tone):
    if platform == "linkedin":
        return """
- Professional tone  
- ~100–120 words  
- No emojis  
- No hashtags  
- Structure: Hook → Insight → Insight → CTA  
        """

    if platform == "instagram":
        return """
- Casual/friendly tone  
- Emojis allowed  
- 5–10 hashtags  
- Add line breaks for readability  
- 2 caption variations separated by "---"  
        """
    

    if platform == "facebook":
        return """
- Balanced tone (semi-casual)  
- 80–150 words  
- Optional emojis  
- 3–5 hashtags  
        """

    if platform == "youtube":
        return """
- 30-second video script  
- Very short sentences  
- Hook in opening 2 seconds  
- 3 bullet-like insights  
- No hashtags  
        """

    return ""


def build_prompt(platform, tone, chunks):
    context = "\n\n".join([f"[{c['id']}] {c['text']}" for c in chunks])
    rules = get_rules(platform, tone)

    return f"""
You are an AI agent that repurposes content for SMB businesses.

User selected:
Platform = {platform}
Tone = {tone}

Follow these rules:
{rules}

Use ONLY these extracted source chunks:
{context}

Write a complete optimized {platform} post.
"""


def generate_text(prompt: str):
    # Local fallback if LLM client not available
    if client is None:
        # Best-effort dummy response to allow frontend testing without API key
        return "LLM client not configured. This is a placeholder output. Set GEMINI_API_KEY to generate real content."

    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt
    )
    # The API used in your code returns .text, adapt if different
    return getattr(response, "text", str(response)).strip()


def validate_output(platform: Platform, text: str):
    words = len(text.split())
    hashtags = re.findall(r"#\w+", text)
    # a simple emoji detection (non-alnum punctuation), may be coarse
    emojis = re.findall(r"[^\w\s,.!?-]", text)

    return {
        "words": words,
        "hashtags": len(hashtags),
        "emojis": len(emojis),
        "has_cta": bool(re.search(r"(follow|comment|learn|visit|click)", text.lower())),
    }


@app.get("/health")
def health():
    return {"status": "OK"}


@app.post("/process", response_model=ContentResponse)
def process(req: ContentRequest):

    start = time.time()

    full_text = fetch_blog(req.blog_url)
    chunks = chunk_text(full_text)
    embeddings = embed_chunks(chunks)

    outputs = []

    for plat in req.platforms:
        goal = f"best sentences for {plat} content creation"

        top_chunks = retrieve_best_chunks(chunks, embeddings, goal)

        prompt = build_prompt(plat, req.tone, top_chunks)

        generated = generate_text(prompt)

        validation = validate_output(plat, generated)

        outputs.append(
            GeneratedOutput(
                platform=plat,
                draft=generated,
                validation=validation,
                used_chunks=[c["id"] for c in top_chunks]
            )
        )

    total_ms = int((time.time() - start) * 1000)

    return ContentResponse(
        blog_url=req.blog_url,
        tone=req.tone,
        outputs=outputs,
        processing_time_ms=total_ms
    )


if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run("backend.main:app", host="0.0.0.0", port=8000, reload=False)
