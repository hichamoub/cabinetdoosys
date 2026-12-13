"""cab-ocr — service d'extraction des pièces comptables (plateforme IA du cabinet, 1 instance par pile).

POST /extract : fichier PDF/JPG/PNG → texte, champs (fournisseur, ICE, IF, date, numéro, HT, TVA, TTC), confiance.
  Paramètre `engine` : tesseract (défaut) | llm | tesseract+llm ; `lang` : langues Tesseract (défaut fra+ara+eng).
  Le LLM est choisi par la pile (LLM_PROVIDER, LLM_MODEL, clés LLM_*_KEY ou OLLAMA_URL) ; sans clé, `llm` est refusé.
GET /health : état du service, langues Tesseract, fournisseurs LLM configurés.
Lot 0 : squelette fonctionnel (Tesseract + règles + branche LLM). Enrichi au lot 3 (schéma strict, apprentissage).
"""
from __future__ import annotations

import io
import json
import logging
import os
import re
import shutil
import subprocess

import numpy as np
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from PIL import Image

log = logging.getLogger("cab-ocr")
logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"))

app = FastAPI(title="doo6 cab-ocr", version="0.1.0")
DEFAULT_LANG = os.environ.get("OCR_LANG", "fra+ara+eng")
PROVIDERS = {
    "anthropic": "LLM_ANTHROPIC_KEY", "openai": "LLM_OPENAI_KEY", "google": "LLM_GOOGLE_KEY",
    "mistral": "LLM_MISTRAL_KEY", "ollama": "OLLAMA_URL",
}


def llm_providers() -> list[str]:
    return [p for p, var in PROVIDERS.items() if os.environ.get(var)]


def tesseract_langs() -> list[str]:
    try:
        out = subprocess.run(["tesseract", "--list-langs"], capture_output=True, text=True, timeout=20).stdout
        return [l.strip() for l in out.splitlines()[1:] if l.strip()]
    except (OSError, subprocess.SubprocessError):
        return []


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "service": "cab-ocr", "tesseract": bool(shutil.which("tesseract")),
            "langs": tesseract_langs(), "llm_providers": llm_providers(),
            "llm_default": os.environ.get("LLM_MODEL", "")}


# ---------------------------------------------------------------- images
def _to_images(data: bytes, filename: str) -> list[Image.Image]:
    if filename.lower().endswith(".pdf") or data[:4] == b"%PDF":
        from pdf2image import convert_from_bytes
        return convert_from_bytes(data, dpi=int(os.environ.get("OCR_DPI", "300")), first_page=1,
                                  last_page=int(os.environ.get("OCR_MAX_PAGES", "5")))
    return [Image.open(io.BytesIO(data)).convert("RGB")]


def _preprocess(img: Image.Image) -> Image.Image:
    """Niveaux de gris, redressement et binarisation (OpenCV) pour améliorer Tesseract sur les photos."""
    import cv2
    arr = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2GRAY)
    arr = cv2.bilateralFilter(arr, 9, 75, 75)
    coords = np.column_stack(np.where(arr < 128))
    if len(coords) > 100:
        angle = cv2.minAreaRect(coords.astype(np.float32))[-1]
        angle = -(90 + angle) if angle < -45 else -angle
        if 0.3 < abs(angle) < 15:
            h, w = arr.shape
            m = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1.0)
            arr = cv2.warpAffine(arr, m, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    arr = cv2.adaptiveThreshold(arr, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 15)
    return Image.fromarray(arr)


def _tesseract(images: list[Image.Image], lang: str) -> tuple[str, float]:
    import pytesseract
    texts, confs = [], []
    for img in images:
        data = pytesseract.image_to_data(_preprocess(img), lang=lang, output_type=pytesseract.Output.DICT)
        words = [(t, float(c)) for t, c in zip(data["text"], data["conf"]) if t.strip() and float(c) >= 0]
        confs += [c for _, c in words]
        texts.append(pytesseract.image_to_string(_preprocess(img), lang=lang))
    return "\n".join(texts), (sum(confs) / len(confs) / 100.0) if confs else 0.0


# ---------------------------------------------------------------- règles (Maroc)
RE_ICE = re.compile(r"\bICE\s*[:n°]*\s*(\d{15})\b", re.I)
RE_IF = re.compile(r"\b(?:I\.?F\.?|identifiant fiscal)\s*[:n°]*\s*(\d{6,9})\b", re.I)
RE_RC = re.compile(r"\bR\.?C\.?\s*[:n°]*\s*(\d{3,8})\b", re.I)
RE_DATE = re.compile(r"\b(\d{1,2})[/.-](\d{1,2})[/.-](\d{4}|\d{2})\b")
RE_NUM = re.compile(r"\b(?:facture|invoice|n°|no|num[ée]ro)\s*[:#]?\s*([A-Z0-9][A-Z0-9/-]{2,20})", re.I)
RE_AMOUNT = re.compile(r"(?<![\d,.])(\d{1,3}(?:[ . ]\d{3})*(?:[.,]\d{2})|\d+[.,]\d{2})(?![\d])")
RE_TOTAL = re.compile(r"(total\s*(?:ttc|t\.t\.c)|net\s*[àa]\s*payer|montant\s*ttc)[^\d]{0,20}(\d[\d . ]*[.,]\d{2})", re.I)
RE_HT = re.compile(r"(total\s*(?:ht|h\.t)|montant\s*ht)[^\d]{0,20}(\d[\d . ]*[.,]\d{2})", re.I)
RE_TVA = re.compile(r"(?:tva|t\.v\.a)[^\d%]{0,20}(\d[\d . ]*[.,]\d{2})", re.I)
RE_RATE = re.compile(r"(\d{1,2})\s*%")


def _num(s: str) -> float | None:
    try:
        return float(s.replace(" ", "").replace(" ", "").replace(".", "").replace(",", ".")) \
            if s.count(",") == 1 and s.count(".") >= 1 else float(s.replace(" ", "").replace(" ", "").replace(",", "."))
    except ValueError:
        return None


def extract_fields(text: str) -> dict:
    f: dict = {}
    if m := RE_ICE.search(text): f["partner_ice"] = m.group(1)
    if m := RE_IF.search(text): f["partner_if"] = m.group(1)
    if m := RE_RC.search(text): f["partner_rc"] = m.group(1)
    if m := RE_DATE.search(text):
        d, mo, y = m.groups(); y = f"20{y}" if len(y) == 2 else y
        f["date"] = f"{y}-{int(mo):02d}-{int(d):02d}"
    if m := RE_NUM.search(text): f["numero"] = m.group(1)
    if m := RE_TOTAL.search(text): f["montant_ttc"] = _num(m.group(2))
    if m := RE_HT.search(text): f["montant_ht"] = _num(m.group(2))
    if m := RE_TVA.search(text): f["tva"] = _num(m.group(1))
    rates = [int(r) for r in RE_RATE.findall(text) if int(r) in (7, 10, 14, 20)]
    if rates: f["taux_tva"] = max(set(rates), key=rates.count)
    if "montant_ttc" not in f:
        amounts = [a for a in (_num(x) for x in RE_AMOUNT.findall(text)) if a]
        if amounts: f["montant_ttc"] = max(amounts); f["montant_ttc_devine"] = True
    first = next((l.strip() for l in text.splitlines() if len(l.strip()) > 3), "")
    if first: f["partner_name_devine"] = first[:80]
    return f


# ---------------------------------------------------------------- LLM
SCHEMA = {"partner_name": "str", "partner_ice": "str|null", "partner_if": "str|null", "date": "AAAA-MM-JJ|null",
          "numero": "str|null", "montant_ht": "float|null", "tva": "float|null", "taux_tva": "int|null",
          "montant_ttc": "float|null", "devise": "MAD|EUR|USD|null", "type_piece": "achat|vente|banque|caisse|frais|autre",
          "echeance": "AAAA-MM-JJ|null", "lignes": "[{libelle, quantite, prix_unitaire, montant}]", "confiance": "0..1"}


def _llm_model() -> str:
    model = os.environ.get("LLM_MODEL")
    if model:
        return model
    provs = llm_providers()
    if not provs:
        raise HTTPException(503, "Aucun fournisseur LLM configuré (LLM_*_KEY ou OLLAMA_URL)")
    return {"anthropic": "anthropic/claude-sonnet-5-5", "openai": "openai/gpt-5", "google": "gemini/gemini-2.5-pro",
            "mistral": "mistral/mistral-large-latest", "ollama": "ollama/qwen2.5vl"}[provs[0]]


def _llm_extract(text: str | None, images: list[Image.Image] | None) -> dict:
    import base64
    import litellm
    litellm.drop_params = True
    for p, var in (("anthropic", "ANTHROPIC_API_KEY"), ("openai", "OPENAI_API_KEY"), ("google", "GEMINI_API_KEY"),
                   ("mistral", "MISTRAL_API_KEY")):
        if os.environ.get(PROVIDERS[p]) and not os.environ.get(var):
            os.environ[var] = os.environ[PROVIDERS[p]]
    if os.environ.get("OLLAMA_URL"):
        os.environ.setdefault("OLLAMA_API_BASE", os.environ["OLLAMA_URL"])
    prompt = ("Tu es un assistant comptable marocain. Extrais de cette pièce comptable un JSON strict, sans commentaire, "
              "au schéma suivant (null si absent) : " + json.dumps(SCHEMA, ensure_ascii=False) +
              ". Montants en nombre (point décimal). Dates AAAA-MM-JJ.")
    content: list[dict] = [{"type": "text", "text": prompt}]
    if text:
        content.append({"type": "text", "text": "Texte OCR :\n" + text[:12000]})
    for img in images or []:
        buf = io.BytesIO(); img.convert("RGB").save(buf, format="JPEG", quality=85)
        content.append({"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," +
                                                             base64.b64encode(buf.getvalue()).decode()}})
    resp = litellm.completion(model=_llm_model(), messages=[{"role": "user", "content": content}],
                              temperature=0, max_tokens=1500)
    raw = resp.choices[0].message.content or ""
    m = re.search(r"\{.*\}", raw, re.S)
    try:
        return json.loads(m.group(0) if m else raw)
    except ValueError:
        raise HTTPException(502, f"Réponse LLM non JSON : {raw[:200]}")


# ---------------------------------------------------------------- API
@app.post("/extract")
async def extract(file: UploadFile = File(...), engine: str = Form("tesseract"), lang: str = Form(DEFAULT_LANG)) -> dict:
    if engine not in ("tesseract", "llm", "tesseract+llm"):
        raise HTTPException(400, "engine : tesseract | llm | tesseract+llm")
    data = await file.read()
    if not data:
        raise HTTPException(400, "fichier vide")
    try:
        images = _to_images(data, file.filename or "")
    except Exception as e:  # noqa: BLE001
        raise HTTPException(400, f"fichier illisible : {e}")
    result: dict = {"filename": file.filename, "pages": len(images), "engine": engine}
    text, conf = "", 0.0
    if engine in ("tesseract", "tesseract+llm"):
        text, conf = _tesseract(images, lang)
        result.update(text=text, ocr_confidence=round(conf, 3), fields_rules=extract_fields(text))
    if engine in ("llm", "tesseract+llm"):
        result["fields_llm"] = _llm_extract(text or None, images if engine == "llm" or conf < 0.6 else None)
        result["llm_model"] = _llm_model()
    result["fields"] = {**result.get("fields_rules", {}), **{k: v for k, v in result.get("fields_llm", {}).items() if v is not None}}
    return result
