"""Transparent baseline contract extraction using patterns + optional spaCy NER.
This is not legal advice and does not guarantee complete extraction. Always review findings.
"""
import re
from datetime import datetime
from collections import OrderedDict

DATE_PATTERNS = [
    r"\b(?:\d{1,2}[-/]\d{1,2}[-/]\d{2,4})\b",
    r"\b(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2},?\s+\d{4}\b",
    r"\b\d{1,2}\s+(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{4}\b",
]
KEYWORDS = OrderedDict([
    ("Payment", ["payment", "pay", "invoice", "fee", "amount", "installment"]),
    ("Delivery", ["deliver", "delivery", "milestone", "complete the work", "completion"]),
    ("Renewal", ["renew", "renewal", "extend the term"]),
    ("Termination", ["terminate", "termination", "cancel", "cancellation"]),
    ("Confidentiality", ["confidential", "non-disclosure", "proprietary information"]),
    ("Maintenance", ["maintenance", "support", "service level"]),
    ("Reporting", ["report", "submit", "submission", "provide notice"]),
])

def extract_text_from_file(path, filename):
    ext = filename.lower().rsplit(".", 1)[-1]
    if ext == "pdf":
        import fitz
        doc = fitz.open(path)
        return "\n".join(page.get_text("text") for page in doc)
    if ext == "docx":
        from docx import Document
        doc = Document(path)
        chunks = [p.text for p in doc.paragraphs]
        for table in doc.tables:
            for row in table.rows:
                chunks.append(" | ".join(cell.text for cell in row.cells))
        return "\n".join(chunks)
    raise ValueError("Only PDF and DOCX files are supported.")

def _parse_date(value):
    for fmt in ("%d/%m/%Y", "%d-%m-%Y", "%m/%d/%Y", "%m-%d-%Y", "%d/%m/%y", "%d-%m-%y",
                "%B %d, %Y", "%B %d %Y", "%d %B %Y"):
        try:
            return datetime.strptime(value.replace(",", ""), fmt.replace(", ", " ")).date()
        except ValueError:
            pass
    return None

def analyze_contract(text):
    clean = re.sub(r"[ \t]+", " ", text or "").strip()
    sentences = re.split(r"(?<=[.!?])\s+|\n+", clean)
    sentences = [s.strip() for s in sentences if len(s.strip()) > 20]
    findings = []
    seen = set()
    for sentence in sentences:
        low = sentence.lower()
        matched = [label for label, words in KEYWORDS.items() if any(w in low for w in words)]
        if matched:
            label = matched[0]
            key = (label, sentence[:100].lower())
            if key not in seen:
                seen.add(key)
                dates = []
                for pat in DATE_PATTERNS:
                    dates.extend(re.findall(pat, sentence, flags=re.I))
                findings.append({
                    "title": f"{label} obligation",
                    "description": sentence[:1200],
                    "category": label,
                    "date_candidates": list(dict.fromkeys(dates)),
                    "priority": "High" if label in ("Payment", "Termination", "Delivery") else "Medium",
                })
    all_dates = []
    for pat in DATE_PATTERNS:
        all_dates.extend(re.findall(pat, clean, flags=re.I))
    all_dates = list(dict.fromkeys(all_dates))[:30]
    summary = " ".join(sentences[:5])[:1800] if sentences else "No readable text was extracted. Please review the uploaded document."
    # Optional spaCy NER enriches organization/date entities when model is installed.
    entities = []
    try:
        import spacy
        try:
            nlp = spacy.load("en_core_web_sm")
            doc = nlp(clean[:100000])
            entities = [{"text": e.text, "label": e.label_} for e in doc.ents if e.label_ in ("ORG", "DATE", "MONEY")][:50]
        except OSError:
            pass
    except ImportError:
        pass
    return {"summary": summary, "obligations": findings[:100], "dates": all_dates, "entities": entities,
            "review_note": "Pattern-based NLP extraction with optional spaCy entities. Confirm every result against the original contract."}
