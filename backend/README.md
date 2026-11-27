# USTyle backend

FastAPI service for COMP1945 Group 18 — AI outfit assistant for HKUST students.

Single-user school demo (no auth). One wardrobe and one profile.

## Setup

Python 3.9+ (3.10+ recommended). From this `backend/` directory:

```bash
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
```

Edit `.env` if you have keys:

```
DEEPSEEK_API_KEY=          # DeepSeek Flash VLM for wardrobe tagging
KIE_API_KEY=               # kie.ai GPT Image-2 virtual try-on
PUBLIC_BASE_URL=           # public HTTPS origin so kie can fetch /uploads/... (e.g. ngrok)
```

Wardrobe uploads require `DEEPSEEK_API_KEY`: every photo must pass AI screening for one standalone clothing item before it is saved. If the key is missing or screening fails, the upload is rejected rather than accepted unchecked. Other features still run without keys, and try-on falls back to a labeled collage.

## Run

```bash
uvicorn app.main:app --reload --host 127.0.0.1 --port 8018
```

API: `http://127.0.0.1:8018`  
Docs: `http://127.0.0.1:8018/docs`  
Health: `http://127.0.0.1:8018/api/health`

Frontend (Vite) should proxy `/api` to this origin. CORS allows `http://localhost:1945` and `http://127.0.0.1:1945`. These ports are dedicated to USTyle so they do not collide with other local apps on 5173/8000.

## Optional Fashion_DB indexer

```bash
python scripts/index_fashion_db.py
```

Writes `app/data/fashion_db_index.json` from GU/H&M/Uniqlo folder names. Recommendation already works from the seeded `app/data/reference_outfits.json`.

## Contract

JSON is camelCase. Endpoints and enums match `docs/API.md` at the repo root.
