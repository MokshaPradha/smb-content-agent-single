# frontend/app.py
import os
import html
import base64
import requests
import streamlit as st
import streamlit.components.v1 as components

BACKEND_URL = os.getenv("BACKEND_URL", "http://127.0.0.1:8000/process")
st.set_page_config(page_title="SMB Content Repurposing Agent", layout="wide")

st.markdown(
    """
<style>
:root{
  --bg1: #070c1f;
  --bg2: #0b1024;
  --accent1: #6d5dfc;
  --accent2: #00c2cb;
  --card-bg: rgba(255,255,255,0.04);
  --muted: #b9c6d6;
}

/* Animated background */
body {
  background: radial-gradient(1200px 600px at 10% 10%, rgba(109,93,252,0.08), transparent 18%),
              radial-gradient(900px 500px at 90% 90%, rgba(0,194,203,0.06), transparent 18%),
              linear-gradient(180deg, var(--bg1), var(--bg2));
  background-size: 200% 200%;
  animation: slowGradient 18s ease infinite;
  color: #edf2fb;
  font-family: 'Inter', system-ui;
}
@keyframes slowGradient {
  0% { background-position: 0% 50%;}
  50% { background-position: 100% 50%;}
  100% { background-position: 0% 50%;}
}

/* Layout */
.block-container { padding-top: 2rem; max-width: 1180px; }

/* Title & subtitle */
.app-title { text-align:center; font-size:1.9rem; font-weight:800; margin-bottom:4px; }
.app-sub { text-align:center; color: var(--muted); margin-bottom:18px; }

/* Input card */
.card {
  background: var(--card-bg);
  border-radius: 14px;
  padding: 12px 18px 14px 18px;
  margin-bottom: 18px;
  border: 1px solid rgba(255,255,255,0.05);
  box-shadow: 0 8px 34px rgba(2,6,23,0.5);
  backdrop-filter: blur(8px);
}

/* Text & input fields refinement */
.stTextInput>div>div>input,
.stSelectbox>div>div>select,
.stTextArea>div>div>textarea {
  background: rgba(0,0,0,0.35);
  border: 1px solid rgba(255,255,255,0.08);
  border-radius: 8px;
  color: #e8edf7;
  font-size: 0.95rem;
  padding: 10px 12px;
  box-shadow: inset 0 0 6px rgba(255,255,255,0.04);
  transition: all 0.2s ease;
}
.stTextInput>div>div>input:focus,
.stSelectbox>div>div>select:focus,
.stTextArea>div>div>textarea:focus {
  border-color: rgba(109,93,252,0.55);
  box-shadow: 0 0 12px rgba(109,93,252,0.3);
  outline: none;
}

/* Reduce spacing above/below inputs */
.stTextInput, .stSelectbox, .stMultiselect {
  margin-top: 0.2rem !important;
  margin-bottom: 0.6rem !important;
}

/* Generate button (centered) */
.center-btn { display:flex; justify-content:center; margin-top:10px; }
.stButton>button {
  background: linear-gradient(90deg, var(--accent1), var(--accent2));
  color: white;
  font-weight: 700;
  border-radius: 999px;
  padding: 12px 30px;
  border: none;
  box-shadow: 0 8px 40px rgba(109,93,252,0.2);
  transition: transform .12s ease, box-shadow .12s ease;
}
.stButton>button:hover { transform: translateY(-3px); box-shadow: 0 18px 50px rgba(109,93,252,0.25); }

/* Post cards */
.post-card {
  background: rgba(255,255,255,0.02);
  border-radius: 12px;
  padding: 18px;
  margin-bottom: 18px;
  border: 1px solid rgba(255,255,255,0.04);
  box-shadow: 0 8px 30px rgba(2,6,23,0.5);
}
.post-title { font-weight:700; font-size:1.05rem; margin-bottom:6px; color:#f7fbff; }
.post-meta { color: var(--muted); font-size:0.9rem; margin-bottom:10px; }

/* Custom action buttons (stacked vertical) */
.button-stack { display:flex; flex-direction:column; gap:10px; align-items:stretch; }
.custom-btn {
  display:inline-block;
  padding: .6rem .95rem;
  border-radius: 12px;
  border: none;
  background: linear-gradient(90deg, #6d5dfc, #00c2cb);
  color: #fff;
  font-weight: 700;
  text-align:center;
  cursor: pointer;
  transition: transform .08s ease, box-shadow .12s ease, opacity .12s;
  box-shadow: 0 8px 28px rgba(2,6,23,0.35);
  width:100%;
  font-size:0.95rem;
}
.custom-btn:hover { transform: translateY(-3px); box-shadow: 0 14px 36px rgba(2,6,23,0.45); opacity:0.98; }

.custom-btn.light {
  background: linear-gradient(90deg, #ffffff, #e6eef8);
  color: #0f172a;
  box-shadow: 0 8px 30px rgba(2,6,23,0.12);
}

/* Footer */
.footer { text-align:center; color: #9fb0cc; margin-top: 28px; font-size:0.9rem; }

</style>
""",
    unsafe_allow_html=True,
)

# -----------------------------
# Subtle particle background canvas
# -----------------------------
components.html(
    """
<canvas id="bgCanvas" style="position:fixed; inset:0; z-index:-1;"></canvas>
<script>
const c=document.getElementById('bgCanvas'),x=c.getContext('2d');
function r(){c.width=innerWidth;c.height=innerHeight}
r();addEventListener('resize',r);
let p=[];
for(let i=0;i<80;i++)
 p.push({x:Math.random()*c.width,y:Math.random()*c.height,vx:(Math.random()-0.5)*0.4,vy:(Math.random()-0.2)*0.4,s:Math.random()*1.8+0.4});
function d(){
 x.clearRect(0,0,c.width,c.height);
 for(let a of p){
   a.x+=a.vx;a.y+=a.vy;
   if(a.x<0)a.x=c.width;if(a.x>c.width)a.x=0;
   if(a.y<0)a.y=c.height;if(a.y>c.height)a.y=0;
   x.beginPath();
   x.fillStyle='rgba(109,93,252,0.25)';
   x.arc(a.x,a.y,a.s,0,6.28);
   x.fill();
 }
 requestAnimationFrame(d);
}
d();
</script>
""",
    height=0,
)

# -----------------------------
# Helper that renders copy/download buttons
# -----------------------------
def render_action_buttons_stack(text: str, filename: str = "content.txt"):
    if not isinstance(text, str):
        text = str(text)
    b64 = base64.b64encode(text.encode("utf-8")).decode("ascii")
    safe_filename = html.escape(filename)
    html_code = f"""
    <div class="button-stack">
      <button class="custom-btn" onclick="navigator.clipboard.writeText(atob('{b64}'))">
        📋 Copy
      </button>
      <a class="custom-btn light" download="{safe_filename}" href="data:text/plain;base64,{b64}">
        💾 Download
      </a>
    </div>
    """
    components.html(html_code, height=90)

# -----------------------------
# Header
# -----------------------------
st.markdown('<div class="app-title">⚡️ SMB Content Repurposing AI Agent</div>', unsafe_allow_html=True)
st.markdown('<div class="app-sub">Transform any blog into high-quality, platform-optimized posts — instantly and beautifully.</div>', unsafe_allow_html=True)

# -----------------------------
# Input Card
# -----------------------------
st.markdown('<div class="card">', unsafe_allow_html=True)
blog_url = st.text_input("🔗 Paste any blog URL (required)")
tone = st.selectbox("🎨 Select tone", ["professional", "casual", "promotional", "formal"])
platforms = st.multiselect("🌍 Select platforms", ["linkedin", "instagram", "facebook", "youtube"], default=["linkedin", "instagram"])

st.markdown('<div class="center-btn">', unsafe_allow_html=True)
generate_btn = st.button("🚀 Generate Content")
st.markdown('</div>', unsafe_allow_html=True)
st.markdown('</div>', unsafe_allow_html=True)  # close input card

# -----------------------------
# Generate action (calls backend)
# -----------------------------
if generate_btn:
    if not blog_url or not blog_url.strip():
        st.warning("Please enter a valid blog URL.")
        st.stop()

    with st.spinner("Generating content... please wait ⏳"):
        try:
            payload = {"blog_url": blog_url, "tone": tone, "platforms": platforms}
            resp = requests.post(BACKEND_URL, json=payload, timeout=120)
            if resp.status_code != 200:
                st.error(f"Backend error {resp.status_code}: {resp.text}")
                st.stop()
            data = resp.json()
        except requests.exceptions.RequestException as e:
            st.error(f"Network/backend error: {e}")
            st.stop()

            st.success("Content generated successfully!")
    if data.get("processing_time_ms") is not None:
        st.info(f"Processing time: {data['processing_time_ms']} ms")

    st.markdown("### 📌 Generated Outputs")

    for idx, out in enumerate(data.get("outputs", []), start=1):
        platform_name = out.get("platform", "platform")
        title = platform_name.capitalize()
        draft = out.get("draft", "")
        validation = out.get("validation", {})
        used_chunks = out.get("used_chunks", [])

        st.markdown('<div class="post-card">', unsafe_allow_html=True)
        st.markdown(f'<div class="post-title">{idx}. {title}</div>', unsafe_allow_html=True)
        st.markdown(f'<div class="post-meta">Used chunks: {used_chunks}</div>', unsafe_allow_html=True)

        edited = st.text_area(f"Edit {title} Post", value=draft, height=220, key=f"edit_{platform_name}")

        col_buttons, col_validation = st.columns([0.28, 0.72])

        with col_buttons:
            render_action_buttons_stack(edited, filename=f"{platform_name}.txt")

        with col_validation:
            with st.expander("✅ Validation Report"):
                st.json(validation)

        st.markdown('</div>', unsafe_allow_html=True)
        st.divider()

# Footer
st.markdown('<div class="footer">Built for AgenThink Hackathon 2025 · Powered by FastAPI, Streamlit & Gemini</div>', unsafe_allow_html=True)

