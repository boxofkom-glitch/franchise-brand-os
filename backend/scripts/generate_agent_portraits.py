"""One-off script: generates the 6 'Brand Creator' meeting-room agent
portraits for the frontend's 3D entrance page (app/page.tsx). These are a
SITE ASSET, not restaurant content for any specific project — deliberately
NOT routed through the per-project AIGenerationLog/budget-cap system, per
explicit user decision (2026-08-25): "hors du cap Urban Crousty puisque
c'est un asset de site, pas du contenu resto."

Run once from backend/: ../.venv/Scripts/python.exe scripts/generate_agent_portraits.py
Saves to frontend/public/agents/<key>.png and prints the real total spend.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.providers.ai.openai_provider import OpenAIImageProvider, IMAGE_COST_ESTIMATE_BY_QUALITY_USD

OUT_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "frontend", "public", "agents")

_STYLE = (
    "GTA V loading-screen character art style: painted, semi-realistic digital illustration, "
    "dramatic cinematic side lighting, strong graphic silhouette, urban night mood, subtle neon "
    "rim light in magenta/fuchsia (#E8349E) and deep black (#0A0A0A), torso-up 3/4 turn pose, "
    "confident expression looking slightly off-camera. Isolated character cutout on a FULLY "
    "TRANSPARENT background — no scenery, no props beyond what the character holds/wears. "
    "Never photorealistic-3D-render, never cartoon/anime, never a real celebrity's likeness."
)

AGENTS = [
    ("overview", "A sharp data/ops analyst, holding a tablet showing a small bar chart, business-casual streetwear jacket."),
    ("concept", "A confident brand strategist / creative director, arms crossed, sharp tailored streetwear."),
    ("directions", "A visual artist / art director, paint-stained jacket, holding a stylus, creative energetic pose."),
    ("brand", "A brand & marketing lead, holding a rolled brand guideline poster, stylish urban outfit."),
    ("menu", "A street-food chef, chef jacket with rolled sleeves, holding a small kraft food tray, confident stance."),
    ("creator", "A game producer / builder type, holding a game controller, hoodie, playful energetic pose."),
]


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    provider = OpenAIImageProvider()
    total = 0.0
    for key, subject in AGENTS:
        prompt = f"{subject} {_STYLE}"
        print(f"Generating {key}...")
        result = provider.generate_image(prompt, size="1024x1536", background="transparent", quality="low")
        out_path = os.path.join(OUT_DIR, f"{key}.png")
        with open(out_path, "wb") as f:
            f.write(result.image_bytes)
        total += result.cost_estimate_usd
        print(f"  saved {out_path} — cost ${result.cost_estimate_usd:.3f} — running total ${total:.3f}")
    print(f"\nDONE. Total spend: ${total:.3f} (quality=low, {len(AGENTS)} portraits)")


if __name__ == "__main__":
    main()
