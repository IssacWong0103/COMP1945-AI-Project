# COMP1945 AI Project - USTyle

**Group #18** | AI Outfit Assistant for HKUST Students

Upload clothes you already own, pick where you’re going, and get outfit combinations from your closet — with scores, explanations, and virtual try-on.

## How it works

1. **Home** — See closet readiness and jump into an occasion.
2. **Closet** — Upload one clothing photo at a time; items are AI-tagged and saved.
3. **Studio** — Choose a venue, then create outfits from your wardrobe.
4. **Try-On** — Render the outfit on your full-body photo and keep the results.
5. **Looks** — Save combinations you like.
6. **Profile** — Body photo and fit attributes used by try-on.

## Interface

Desktop UI of each tab, captured from a live closet with uploaded items.

### Home

![USTyle Home](docs/screenshots/ustyle-home.png)

### Closet

![USTyle Closet with uploaded wardrobe items](docs/screenshots/ustyle-closet.png)

### Studio

![USTyle Studio outfit recommendations](docs/screenshots/ustyle-studio.png)

### Try-On

Rendered try-on photos stored from previous Studio runs:

![USTyle Try-On gallery of rendered results](docs/screenshots/ustyle-try-on.png)

Open a result to view, download, or save it:

![USTyle Try-On rendered result preview](docs/screenshots/ustyle-try-on-result.png)

### Looks

![USTyle Looks saved try-on](docs/screenshots/ustyle-looks.png)

### Profile

![USTyle Profile with full-body photo](docs/screenshots/ustyle-profile.png)

## Quick start

```bash
# Backend (port 8018)
cd backend
source .venv/bin/activate   # or: python3 -m venv .venv && pip install -r requirements.txt
uvicorn app.main:app --reload --host 127.0.0.1 --port 8018

# Frontend (port 1945) — separate terminal
cd frontend
npm install
npm run dev
```

Open [http://127.0.0.1:1945](http://127.0.0.1:1945). Details: `frontend/README.md`, `backend/README.md`, `docs/API.md`.

## Fashion Database

Reference images of model photos from fashion retailers, categorized by style. Used for outfit recommendation.

Images are committed under `Fashion_DB/{brand}/{style}/`. Clone the repo to get the full set.

### Brands

| Brand | Images |
|-------|--------|
| H&M | 400 |
| Uniqlo | 264 |
| GU | 186 |

### Categories

- `Casual` - T-shirts, hoodies, sweaters, polos
- `Business_Smart` - Shirts, blazers
- `Outerwear` - Coats, jackets, parkas
- `Bottoms` - Pants, jeans, shorts, skirts
- `Formal_Dress` - Dresses, jumpsuits
- `Athletic_Sport` - Sportswear, activewear
- `Loungewear` - Loungewear, sleepwear
- `Streetwear` - Streetwear looks

### Image Sources

- **H&M HK** (hm.com/en_hk)
- **Uniqlo US** (uniqlo.com/us)
- **GU** (gu-global.com)
