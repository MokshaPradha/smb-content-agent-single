# SMB Content Repurposing Agent

## Requirements
- Python 3.10+ recommended
- A Gemini API key (if you want the real LLM outputs)

## Setup (Linux / macOS)
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# edit .env to add GEMINI_API_KEY
chmod +x run.sh
./run.sh

