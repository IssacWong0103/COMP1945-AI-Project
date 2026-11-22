"""RQ6 — generate virtual try-ons and rate them with two LLM judges.

Seeds a consented full-body photo, uploads complete wardrobes, recommends one
outfit per venue, calls /api/try-on, then scores the generated images on the
1–5 try-on rubric. Outfit-quality rows already in quality_metrics.json are
left untouched.

Usage:
    USTYLE_BASE_URL=http://127.0.0.1:8001 \\
    USTYLE_DB_PATH=evaluation/runtime/rq6.db \\
    USTYLE_UPLOADS_DIR=evaluation/runtime/rq6_uploads \\
    backend/.venv/bin/python evaluation/scripts/run_tryon_eval.py
"""

from __future__ import annotations

import csv
import json
import os
import statistics
import sys
import time
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "backend"))

import common  # noqa: E402

VENUES = ["lecture", "careerFair", "casualDate", "hallGathering", "formal"]
MIN_BODY_BYTES = 8_000


def usable_body_photos(body_dir: Path) -> list[Path]:
    if not body_dir.is_dir():
        return []
    photos = [
        p
        for p in sorted(body_dir.iterdir())
        if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"} and p.stat().st_size >= MIN_BODY_BYTES
    ]
    return photos


def is_complete_wardrobe(manifest: dict) -> bool:
    cats = {item.get("expected_category") for item in manifest.get("items", [])}
    has_core = {"top", "bottom"}.issubset(cats) or "dress" in cats
    return has_core and "shoes" in cats


def clear_wardrobe(client: httpx.Client) -> None:
    response = client.get(f"{common.BASE_URL}/api/wardrobe/items", timeout=30.0)
    response.raise_for_status()
    for item in response.json().get("items", []):
        client.delete(f"{common.BASE_URL}/api/wardrobe/items/{item['id']}", timeout=30.0)


def seed_wardrobe(client: httpx.Client, items: list[dict], uploads_dir: Path, throttle_s: float) -> int:
    seeded = 0
    for entry in items:
        image_path = uploads_dir / entry["filename"]
        if not image_path.is_file():
            print(f"    ! missing {image_path}")
            continue
        with image_path.open("rb") as fh:
            response = client.post(
                f"{common.BASE_URL}/api/wardrobe/items",
                files={"file": (image_path.name, fh, common.image_mime(image_path))},
                timeout=120.0,
            )
        if response.status_code == 201:
            seeded += 1
            print(f"    seeded {entry['filename']}")
        else:
            detail = ""
            try:
                detail = response.json().get("detail", "")
            except Exception:  # noqa: BLE001
                detail = response.text[:160]
            print(f"    ! upload failed {entry['filename']} ({response.status_code}) {detail}")
        if throttle_s > 0:
            time.sleep(throttle_s)
    return seeded


def seed_profile(client: httpx.Client, body_photo: Path) -> tuple[bool, str]:
    with body_photo.open("rb") as fh:
        response = client.put(
            f"{common.BASE_URL}/api/profile",
            files={"file": (body_photo.name, fh, common.image_mime(body_photo))},
            data={"gender": "preferNot"},
            timeout=120.0,
        )
    detail = ""
    try:
        body = response.json()
        if response.status_code != 200:
            detail = str(body.get("detail") or body)
        else:
            detail = str(body.get("bodyPhotoUrl") or "ok")
    except Exception:  # noqa: BLE001
        detail = response.text[:240]
    return response.status_code == 200, detail


def recommend(client: httpx.Client, venue: str) -> tuple[int, dict]:
    response = client.post(
        f"{common.BASE_URL}/api/recommend",
        json={"venue": venue, "useReference": True},
        timeout=120.0,
    )
    body: dict = {}
    try:
        body = response.json()
    except Exception:  # noqa: BLE001
        body = {"detail": response.text[:240]}
    return response.status_code, body


def try_on(client: httpx.Client, outfit_id: str, timeout_s: float = 150.0) -> dict:
    started = time.perf_counter()
    response = client.post(
        f"{common.BASE_URL}/api/try-on",
        json={"outfitId": outfit_id},
        timeout=180.0,
    )
    elapsed_ms = (time.perf_counter() - started) * 1000
    body: dict = {}
    try:
        body = response.json()
    except Exception:  # noqa: BLE001
        body = {"detail": response.text[:240]}
    status = body.get("status") or ""
    mode = body.get("mode")
    url = body.get("tryOnUrl") or body.get("try_on_url")
    if response.status_code == 200 and status == "processing":
        deadline = time.time() + timeout_s
        while time.time() < deadline:
            time.sleep(3.0)
            try:
                history = client.get(f"{common.BASE_URL}/api/try-ons", timeout=30.0).json()
            except Exception:  # noqa: BLE001
                continue
            for row in history.get("results", []):
                if row.get("outfitId") == outfit_id and row.get("status") == "ready":
                    status = "ready"
                    url = row.get("tryOnUrl") or row.get("try_on_url") or url
                    break
            if status == "ready":
                break
        elapsed_ms = (time.perf_counter() - started) * 1000
    return {
        "http_status": response.status_code,
        "status": status,
        "mode": mode,
        "try_on_url": url,
        "elapsed_ms": round(elapsed_ms, 1),
        "detail": None if response.status_code == 200 else body.get("detail"),
    }


def merge_tryon_metrics(tryon_block: dict) -> None:
    path = common.RESULTS_AGG / "quality_metrics.json"
    existing: dict = {}
    if path.is_file():
        existing = json.loads(path.read_text(encoding="utf-8"))
    existing["tryon"] = tryon_block
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(existing, indent=2), encoding="utf-8")


def append_tryon_csv(rows: list[dict]) -> None:
    raw_path = common.RESULTS_RAW / "quality_ratings.csv"
    columns = [
        "type",
        "item_id",
        "venue",
        "judge",
        "venue_appropriate",
        "visually_cohesive",
        "complete",
        "practical",
        "identity",
        "proportions",
        "realism",
        "artifacts",
        "garments_kept",
        "justification",
    ]
    existing: list[dict] = []
    if raw_path.is_file():
        with raw_path.open(encoding="utf-8", newline="") as fh:
            existing = [row for row in csv.DictReader(fh) if row.get("type") != "tryon"]
    raw_path.parent.mkdir(parents=True, exist_ok=True)
    with raw_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        for row in existing + rows:
            writer.writerow(row)


def main() -> None:
    data_root = common.DATA_DIR
    uploads_dir = data_root / "uploads"
    body_photos = usable_body_photos(data_root / "body_photos")
    if not body_photos:
        print("No usable body photo in evaluation/data/body_photos/ (need a real full-body JPEG ≥ 8 KB).")
        sys.exit(1)
    body_photo = body_photos[0]
    print(f"Using body photo: {body_photo.name} ({body_photo.stat().st_size} bytes)")

    manifests = [m for m in common.load_wardrobe_manifests(data_root / "wardrobes") if is_complete_wardrobe(m)]
    # Two complete closets is enough for 5–10 try-ons without a huge tagging bill.
    manifests = manifests[:2]
    if not manifests:
        print("No complete wardrobe manifests found.")
        sys.exit(1)

    records: list[dict] = []
    with httpx.Client() as client:
        health = client.get(f"{common.BASE_URL}/api/health", timeout=5.0)
        health.raise_for_status()
        print("backend", health.json())

        ok, detail = seed_profile(client, body_photo)
        print(f"profile seed: {ok} {detail}")
        if not ok:
            sys.exit(1)

        for manifest in manifests:
            print(f"\n=== wardrobe {manifest.get('case_id')} ===")
            clear_wardrobe(client)
            seeded = seed_wardrobe(client, manifest["items"], uploads_dir, throttle_s=1.0)
            print(f"    seeded {seeded}/{len(manifest['items'])} items")
            if seeded < 3:
                print("    ! closet too small, skipping")
                continue
            for venue in VENUES:
                status, body = recommend(client, venue)
                outfits = (body or {}).get("outfits") or []
                if status != 200 or not outfits:
                    print(f"    ! recommend {venue} failed ({status}) {body.get('detail')}")
                    records.append(
                        {
                            "wardrobe": manifest.get("case_id"),
                            "venue": venue,
                            "outfit_id": None,
                            "http_status": status,
                            "status": "recommend_failed",
                            "mode": None,
                            "try_on_url": None,
                            "elapsed_ms": 0.0,
                            "detail": body.get("detail"),
                            "recorded_at": common.now_iso(),
                        }
                    )
                    continue
                outfit = outfits[0]
                outfit_id = outfit.get("id")
                print(f"    try-on {venue} outfit={outfit_id}")
                result = try_on(client, outfit_id)
                result.update(
                    {
                        "wardrobe": manifest.get("case_id"),
                        "venue": venue,
                        "outfit_id": outfit_id,
                        "categories": outfit.get("categories") or [i.get("category") for i in outfit.get("items") or []],
                        "recorded_at": common.now_iso(),
                    }
                )
                print(
                    f"      -> {result.get('http_status')} {result.get('status')} "
                    f"mode={result.get('mode')} {result.get('elapsed_ms')}ms"
                )
                records.append(result)

    common.write_jsonl(common.RESULTS_RAW / "tryon_eval_results.jsonl", records)
    manifest = common.base_manifest()
    manifest.update(
        {
            "body_photo": body_photo.name,
            "wardrobes": [m.get("case_id") for m in manifests],
            "venues": VENUES,
            "n_attempted": len(records),
            "n_ready": sum(1 for r in records if r.get("status") == "ready"),
            "modes": {
                mode: sum(1 for r in records if r.get("mode") == mode)
                for mode in sorted({r.get("mode") for r in records if r.get("mode")})
            },
        }
    )
    common.write_jsonl(common.RESULTS_RAW / "tryon_eval_manifest.jsonl", [manifest])
    print(f"\nWrote {len(records)} try-on records. Ready: {manifest['n_ready']}")

    # Rate generated images. Import after env is already pointing at the RQ6 runtime.
    from run_quality_rating import (  # noqa: E402
        JUDGES,
        TRYON_QUESTIONS,
        _clamp,
        load_outfits,
        rate_tryon,
    )

    outfits = [o for o in load_outfits() if o.get("try_on_path")]
    print(f"Rating {len(outfits)} try-on images with {len(JUDGES)} judges")
    rows: list[dict] = []
    failures = 0
    for judge_name, temperature in JUDGES:
        for outfit in outfits:
            try:
                rating = rate_tryon(outfit, temperature=temperature)
            except Exception as exc:  # noqa: BLE001
                print(f"try-on rating failed for {outfit['id']} ({judge_name}): {exc}")
                failures += 1
                continue
            trow = {
                "type": "tryon",
                "item_id": outfit["id"],
                "venue": outfit["venue"],
                "judge": judge_name,
                "justification": str(rating.get("justification") or "").strip(),
            }
            for key, _ in TRYON_QUESTIONS:
                trow[key] = _clamp(rating.get(key))
            rows.append(trow)
            print(
                f"  {judge_name} {outfit['venue']} {outfit['id'][:8]} "
                + " ".join(f"{k}={trow[k]}" for k, _ in TRYON_QUESTIONS)
            )

    append_tryon_csv(rows)

    tryon_block = None
    if rows:
        question_means = {}
        for key, label in TRYON_QUESTIONS:
            values = [r[key] for r in rows if key in r]
            question_means[label] = round(float(statistics.mean(values)), 2) if values else None
        overall = [statistics.mean([r[k] for k, _ in TRYON_QUESTIONS if k in r]) for r in rows]
        a_rows = [r for r in rows if r.get("judge") == "judge_a"]
        b_rows = [r for r in rows if r.get("judge") == "judge_b"]
        paired = 0
        agree = 0
        b_by_id = {r["item_id"]: r for r in b_rows}
        for a in a_rows:
            b = b_by_id.get(a["item_id"])
            if not b:
                continue
            for key, _ in TRYON_QUESTIONS:
                paired += 1
                if abs(int(a.get(key, 0)) - int(b.get(key, 0))) <= 1:
                    agree += 1
        fidelity_values = [r["garments_kept"] for r in rows if "garments_kept" in r]
        tryon_block = {
            "count": len(rows),
            "n_items": len({r["item_id"] for r in rows}),
            "overall_mean": round(float(statistics.mean(overall)), 2),
            "questions": question_means,
            "judge_agreement_within_1": round(agree / paired, 4) if paired else None,
            "garment_fidelity_ge4": round(
                sum(1 for v in fidelity_values if v >= 4) / len(fidelity_values), 4
            )
            if fidelity_values
            else None,
            "modes": manifest["modes"],
            "body_photo": body_photo.name,
            "threshold": 3.5,
            "questions_meeting_threshold": {
                label: (mean is not None and mean >= 3.5) for label, mean in question_means.items()
            },
        }
        merge_tryon_metrics(tryon_block)

    print(f"Rated {len(rows)} try-on scores ({failures} failed calls).")
    if tryon_block:
        print(json.dumps(tryon_block, indent=2))


if __name__ == "__main__":
    main()
