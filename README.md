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

## AI APIs

USTyle is powered by two external AI models. Outfit ranking itself (which pieces to wear for a lecture vs a career fair) is computed locally from wardrobe tags, venue formality, colour cohesion, and the fashion-caption index. The APIs below handle **vision understanding** and **image generation**.

### 1. DeepSeek Flash (`deepseek-flash`)

Vision-language model via `https://api.deepseek.com/chat/completions`. We send a clothing or body photo plus a strict JSON prompt; the model returns structured labels we store and later score against.

| Where in the app | What the API does |
| --- | --- |
| **Closet upload** | Screens every photo: is this clothing, and is it **one standalone item** (a pair of shoes counts as one)? Rejects pets, scenery, people wearing outfits, collages, and multi-item shots. For accepted items it catalogues **category** (top / bottom / outerwear / dress / shoes / accessory), **colour**, **cut**, **style**, **formality 0–100**, **item gender**, and a short factual description. Those tags unlock Studio and drive matching. |
| **Profile photo check** | Confirms a body photo is **full-body** (head to feet) and that the **face is visible**, so try-on has a usable identity image. |
| **Profile analysis** | Infers **apparent gender** and a **hex skin tone** from exposed skin (face, arms, or legs). The UI pre-fills those fields; try-on later uses them so generated clothes sit on the same person. |
| **Studio (after ranking)** | Looks at a matched fashion-database model photo and writes 1–2 sentences on **how** the look is styled (layering, tucks, cuffs, proportions). This does **not** change which outfits are chosen; it is styling guidance passed into try-on. |

Without DeepSeek Flash, wardrobe uploads cannot be verified and are rejected. Profile analysis can fall back to a local skin-tone heuristic; the full-body check is skipped if the call fails.

### 2. GPT Image-2 (`gpt-image-2-image-to-image`)

Image-to-image generator used for **virtual try-on**. Studio’s **Try on** action sends:

1. the student’s full-body photo (identity, pose, body shape),
2. the selected wardrobe item photos (the actual garments),
3. an optional fashion-database model photo (styling reference only),
4. a prompt: keep the **same person**, dress them in the listed garments, respect height / weight / gender / skin tone, campus-appropriate photorealistic output.

GPT Image-2 composites those references into a new full-body photograph (2:3, ~1K). Results are stored under Try-On and can be saved to Looks. If generation is unavailable, the app falls back to a labelled collage of the same pieces so the flow still completes.

```
Closet photo ──► DeepSeek Flash ──► tags in the database
Profile photo ──► DeepSeek Flash ──► full-body check + skin tone / gender
Studio create ──► local matcher ──► outfits (+ optional DeepSeek styling note)
Try-On        ──► GPT Image-2   ──► rendered photo of you in those clothes
```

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
