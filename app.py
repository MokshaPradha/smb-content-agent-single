# app.py — single-file Streamlit app with improved UI, copy + download buttons
import os
import re
import time
import base64
import traceback
from typing import List, Literal, Dict, Any

import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv

import streamlit as st
import streamlit.components.v1 as components

# ---------------------------
# Config & lazy clients
# ---------------------------
load_dotenv()
API_KEY = os.getenv("GEMINI_API_KEY")  # may be None
client = None

def get_genai_client():
    global client
    if client is not None:
        return client
    if not API_KEY:
        return None
    try:
        from google import genai
        client = genai.Client(api_key=API_KEY)
        return client
    except Exception as e:
        print("Error initializing genai client:", e)
        return None

# lazy embed model
embed_model = None
def get_embed_model():
    global embed_model
    if embed_model is not None:
        return embed_model
    try:
        from sentence_transformers import SentenceTransformer
        embed_model = SentenceTransformer("all-MiniLM-L6-v2")
        return embed_model
    except Exception as e:
        print("Error loading embedding model:", e)
        embed_model = None
        return None

# ---------------------------
# Utility functions (same logic)
# ---------------------------
Platform = Literal["linkedin", "instagram", "facebook", "youtube"]
Tone = Literal["professional", "casual", "promotional", "formal"]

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
        raise RuntimeError(f"Error fetching blog: {e}")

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
    return [c.strip() for c in chunks if len(c.split()) > 6][:15]

def embed_chunks(chunks: List[str]):
    m = get_embed_model()
    if m is None:
        raise RuntimeError("Embedding model not available. Check logs or install sentence-transformers.")
    return m.encode(chunks)

def retrieve_best_chunks(chunks, embeddings, goal: str, k=4):
    m = get_embed_model()
    if m is None:
        return [{"id": i, "text": chunks[i]} for i in range(min(k, len(chunks)))]
    q = m.encode([goal])
    from sklearn.metrics.pairwise import cosine_similarity
    sims = cosine_similarity(q, embeddings)[0]
    idxs = sims.argsort()[::-1][:k]
    return [{"id": int(i), "text": chunks[i]} for i in idxs]

def get_rules(platform: Platform, tone: Tone):
    if platform == "linkedin":
        return ("- Professional tone  \n"
                "- ~100–120 words  \n"
                "- No emojis  \n"
                "- No hashtags  \n"
                "Structure: Hook → Insight → Insight → CTA")
    if platform == "instagram":
        return ("- Casual/friendly tone  \n"
                "- Emojis allowed  \n"
                "- 5–10 hashtags  \n"
                "- Line breaks for readability  \n"
                "Provide 2 caption variations separated by '---'")
    if platform == "facebook":
        return ("- Balanced tone (semi-casual)  \n"
                "- 80–150 words  \n"
                "- Optional emojis  \n"
                "- 3–5 hashtags")
    if platform == "youtube":
        return ("- 30-second video script  \n"
                "- Very short sentences  \n"
                "- Hook in opening 2 seconds  \n"
                "- 3 bullet-like insights  \n"
                "- No hashtags")
    return ""

def build_prompt(platform, tone, chunks):
    context = "\n\n".join([f"[{c['id']}] {c['text']}" for c in chunks])
    rules = get_rules(platform, tone)
    return f"""You are an AI agent that repurposes content for SMB businesses.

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
    g = get_genai_client()
    if g is None:
        raise RuntimeError("GenAI/Gemini client not initialized. Set GEMINI_API_KEY in .env or as an env var.")
    response = g.models.generate_content(model="gemini-2.5-flash", contents=prompt)
    return getattr(response, "text", str(response)).strip()

def validate_output(platform: str, text: str):
    words = len(text.split())
    hashtags = re.findall(r"#\w+", text)
    emojis = re.findall(r"[^\w\s,.!?-]", text)
    return {
        "words": words,
        "hashtags": len(hashtags),
        "emojis": len(emojis),
        "has_cta": bool(re.search(r"(follow|comment|learn|visit|click)", text.lower())),
    }

# ---------------------------
# UI Styling (modern, dark)
# ---------------------------
st.set_page_config(page_title="SMB Content Repurposing", layout="wide", initial_sidebar_state="collapsed")

CSS = """
/* Fonts and base */
html, body, [class*="css"]  {
  font-family: Inter, ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial;
}

/* Background gradient */
[data-testid="stAppViewContainer"] {
  background: linear-gradient(180deg, #071028 0%, #07182a 50%, #061220 100%);
  color: #e6eef8;
}

/* Header */
.header {
  display:flex;
  align-items:center;
  gap:18px;
  padding:20px 8px 8px 8px;
}
.logo {
  width:56px;height:56px;border-radius:12px;
  background:linear-gradient(135deg,#6d5dfc,#00c2cb);
  display:flex;align-items:center;justify-content:center;
  box-shadow: 0 8px 30px rgba(13,20,40,0.6);
  color:white;font-weight:800;font-size:22px;
}

/* Card */
.card {
  background: linear-gradient(180deg, rgba(255,255,255,0.02), rgba(255,255,255,0.01));
  border-radius:12px;
  padding:16px;
  border: 1px solid rgba(255,255,255,0.04);
  box-shadow: 0 10px 30px rgba(2,6,23,0.6);
}

/* Input fields */
.stTextInput>div>div>input, .stSelectbox>div>div>select, .stTextArea>div>div>textarea {
  background: rgba(255,255,255,0.03);
  border-radius:8px;
  border: 1px solid rgba(255,255,255,0.06);
  color: #e6eef8;
}

/* Buttons */
.btn-primary {
  background: linear-gradient(90deg,#6d5dfc,#00c2cb);
  color: white; border-radius:999px; padding:10px 20px; font-weight:700;
  box-shadow: 0 12px 40px rgba(109,93,252,0.12);
  border: none;
}
.small-btn {
  display:inline-block; padding:8px 12px; border-radius:8px; font-weight:700; border:none;
}

/* Output card */
.output-card {
  background: linear-gradient(180deg, rgba(255,255,255,0.015), rgba(255,255,255,0.01));
  border-radius:10px; padding:14px; border: 1px solid rgba(255,255,255,0.03);
}
.meta { color: #9fb0cc; font-size:0.9rem; }

/* Copy/Download buttons layout */
.action-stack { display:flex; gap:8px; align-items:center; }
"""
st.markdown(f"<style>{CSS}</style>", unsafe_allow_html=True)

# header
st.markdown(
    """
    <div class="header">
      <div class="logo">⚡</div>
      <div>
        <div style="font-size:22px;font-weight:800;color:#f5f9ff">SMB Content Repurposing</div>
        <div style="color:#9fb0cc;font-size:13px;margin-top:4px">Turn any article into platform-optimized posts</div>
      </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# small help in the top-right using an expander (keeps UI clean)
with st.expander("ℹ️ Help & tips", expanded=False):
    st.markdown("""
- Create a `.env` in this folder with `GEMINI_API_KEY=...` or set the env var before running.
- If the embedding model is slow on first run, wait 10-40s (first-time download).
- Use public blog URLs (not behind paywalls).
    """)

st.markdown("")  # spacing

# ---------------------------
# Main input card
# ---------------------------
with st.container():
    st.markdown('<div class="card">', unsafe_allow_html=True)
    col1, col2 = st.columns([3,1])
    with col1:
        blog_url = st.text_input("🔗 Paste blog URL", placeholder="https://example.com/article")
        tone = st.selectbox("Tone", ["professional", "casual", "promotional", "formal"])
        platforms = st.multiselect("Platforms", ["linkedin", "instagram", "facebook", "youtube"], default=["linkedin", "instagram"])
    with col2:
        st.write("")  # spacing
        # big generate button
        generate = st.button("🚀 Generate", key="generate", help="Generate platform-optimized posts", args=None)
    st.markdown("</div>", unsafe_allow_html=True)

# If API key missing, show unobtrusive warning (not a big banner)
if not API_KEY:
    st.warning("GEMINI_API_KEY not set — generation disabled. Add .env or set environment variable to enable.", icon="⚠️")

# ---------------------------
# Generation flow and output rendering
# ---------------------------
def render_copy_download_buttons(text: str, filename: str):
    """
    Renders a styled copy button and a download link using components.html.
    """
    safe_filename = filename.replace(" ", "_")
    b64 = base64.b64encode(text.encode("utf-8")).decode("ascii")
    html_code = f"""
    <div class="action-stack">
      <button class="small-btn" style="background:linear-gradient(90deg,#6d5dfc,#00c2cb); color:white; border-radius:8px; padding:8px 12px;cursor:pointer;"
        onclick="navigator.clipboard.writeText(atob('{b64}'))">
        📋 Copy
      </button>
      <a download="{safe_filename}" href="data:text/plain;base64,{b64}" class="small-btn" style="background:#ffffff; color:#0b1220; border-radius:8px; padding:8px 12px; text-decoration:none; font-weight:700;">
        💾 Download
      </a>
    </div>
    """
    components.html(html_code, height=48)

if generate:
    if not blog_url or not blog_url.strip():
        st.error("Please enter a valid blog URL.")
        st.stop()

    with st.spinner("Fetching article and generating content... this may take up to a minute on first run"):
        start = time.time()
        try:
            full_text = fetch_blog(blog_url)
            chunks = chunk_text(full_text)
            if not chunks:
                st.error("Couldn't extract enough text from the article.")
                st.stop()

            # compute embeddings
            try:
                embeddings = embed_chunks(chunks)
            except Exception as e:
                st.error("Embedding error (see details)")
                st.code(traceback.format_exc())
                st.stop()

            outputs = []
            for plat in platforms:
                goal = f"best sentences for {plat} content creation"
                top_chunks = retrieve_best_chunks(chunks, embeddings, goal)
                prompt = build_prompt(plat, tone, top_chunks)
                try:
                    generated = generate_text(prompt)
                except Exception as e:
                    generated = f"LLM/Gemini error: {e}\n\nTraceback:\n{traceback.format_exc()}"
                validation = validate_output(plat, generated)
                outputs.append({
                    "platform": plat,
                    "draft": generated,
                    "validation": validation,
                    "used_chunks": [c["id"] for c in top_chunks]
                })
            elapsed = int((time.time() - start) * 1000)
        except Exception as e:
            st.error("Failed to generate. See details:")
            st.code(traceback.format_exc())
            st.stop()

    # show processing time
    st.success(f"Done — {elapsed} ms")

    # Render outputs with cards and copy/download
    for i, out in enumerate(outputs, start=1):
        st.markdown(f'<div class="output-card">', unsafe_allow_html=True)
        st.markdown(f"**{i}. {out['platform'].capitalize()}**")
        st.markdown(f"<div class='meta'>Used chunks: {out['used_chunks']}</div>", unsafe_allow_html=True)
        edited = st.text_area(f"Edit {out['platform']}", value=out['draft'], height=200, key=f"edit_{i}")
        # actions
        render_copy_download_buttons(edited, filename=f"{out['platform']}.txt")
        with st.expander("✅ Validation & meta"):
            st.json(out["validation"])
        st.markdown("</div>", unsafe_allow_html=True)
        st.markdown("")  # spacing

    # final footer
    st.markdown("---")
    st.markdown('<div style="text-align:center;color:#9fb0cc">Built with FastAPI-style logic inside Streamlit · Keep GEMINI key secret</div>', unsafe_allow_html=True)
