"""
ai_resume_analyzer.py

Simple AI Resume Analyzer:
- Input: resume text (or plain .txt file)
- Output: JSON-like report with detected skills, education, years of experience estimate,
  match score vs a target job profile, and suggestions.

Two modes:
- lightweight: uses regex + keyword matching (no external deps)
- spacy: better NER and POS if spaCy installed

Usage:
    python ai_resume_analyzer.py --resume sample_resume.txt --profile job_profile.json --mode lightweight
"""

import re
import json
import argparse
from collections import Counter, defaultdict
from typing import List, Dict, Any

# ---------- Configuration ----------
# Default skills dictionary (add/replace with your domain-specific skills)
DEFAULT_SKILLS = [
    "python", "c++", "c", "java", "javascript", "react", "node", "django",
    "flask", "sql", "mysql", "postgresql", "mongodb", "aws", "azure",
    "docker", "kubernetes", "git", "linux", "embedded", "stm32", "raspberry",
    "tensorflow", "pytorch", "opencv", "matlab", "verilog", "vhdl", "labview"
]

EDUCATION_KEYWORDS = {
    "phd": ["phd", "doctor of philosophy"],
    "masters": ["master of", "m.sc", "msc", "mtech", "m.tech", "ms ", "m.s."],
    "bachelors": ["bachelor of", "b.sc", "bsc", "btech", "b.tech", "be ", "b.e."]
}

# ---------- Utility functions ----------
def load_text(path: str) -> str:
    with open(path, "r", encoding="utf-8") as f:
        return f.read()

def normalize(text: str) -> str:
    return text.lower()

# ---------- Lightweight analyzers ----------
def extract_skills_light(text: str, skill_list: List[str]) -> Dict[str, int]:
    t = normalize(text)
    counts = {}
    for skill in skill_list:
        pattern = r"\b" + re.escape(skill.lower()) + r"\b"
        m = re.findall(pattern, t)
        if m:
            counts[skill] = len(m)
    return counts

def estimate_years_experience_light(text: str) -> float:
    """
    Simple heuristic:
    - Find phrases like 'X years', 'X+ years', 'X-year' and take the maximum found.
    - Fall back to counting 'experience' sentences.
    """
    t = normalize(text)
    years = []
    for m in re.finditer(r"(\d{1,2}(?:\.\d)?)\s*(?:\+|-)?\s*(?:years|yrs|year|yr)\b", t):
        try:
            years.append(float(m.group(1)))
        except:
            pass
    if years:
        return max(years)
    # fallback heuristic
    if "experience" in t:
        # crude fallback: 1-3 years if 'experience' exists
        return 2.0
    return 0.0

def detect_education_light(text: str) -> List[str]:
    t = normalize(text)
    found = []
    for level, keywords in EDUCATION_KEYWORDS.items():
        for kw in keywords:
            if kw in t:
                found.append(level)
                break
    return found

# ---------- spaCy enhanced analyzers (optional) ----------
def load_spacy_model():
    try:
        import spacy
        # prefer small English model
        nlp = spacy.load("en_core_web_sm")
        return nlp
    except Exception as e:
        raise RuntimeError(
            "spaCy model load failed. Ensure `spacy` and `en_core_web_sm` are installed."
        )

def extract_skills_spacy(nlp, text: str, skill_list: List[str]):
    doc = nlp(text)
    noun_chunks = set(chunk.text.lower() for chunk in doc.noun_chunks)
    ents = set(ent.text.lower() for ent in doc.ents)
    # search skills both in noun_chunks and raw text occurrences
    raw_counts = extract_skills_light(text, skill_list)
    # augment from noun_chunks
    combined = Counter()
    combined.update(raw_counts)
    for skill in skill_list:
        if skill in noun_chunks or skill in ents:
            combined[skill] += 1
    return dict(combined)

def extract_education_spacy(nlp, text: str):
    doc = nlp(text)
    ed_found = []
    t = normalize(text)
    ed_found.extend(detect_education_light(text))
    # Check for degree-like named entities
    for ent in doc.ents:
        if ent.label_ in ("ORG", "PERSON", "NORP", "WORK_OF_ART"):
            # not perfect, but sometimes degrees are captured as entities
            pass
    return list(set(ed_found))

# ---------- Scoring & matching ----------
def compute_match_score(detected_skills: Dict[str,int], profile_skills: Dict[str, int],
                        detected_years: float, profile_years_min: float) -> Dict[str, Any]:
    """
    - skill_match_ratio = matched_skills / required_skills
    - years_score  = 1 if detected_years >= profile_years_min else detected_years/profile_years_min
    - overall_score = weighted sum (skills 70%, years 30%)
    """
    required_skills = set(profile_skills.keys())
    matched_skills = set(k for k in detected_skills.keys() if k in required_skills)
    if required_skills:
        skill_match_ratio = len(matched_skills) / len(required_skills)
    else:
        skill_match_ratio = 1.0

    years_score = 1.0 if profile_years_min <= 0 else min(1.0, detected_years / profile_years_min)
    overall = 0.7 * skill_match_ratio + 0.3 * years_score

    suggestions = []
    missing = list(required_skills - matched_skills)
    if missing:
        suggestions.append(f"Add experience or keywords for: {', '.join(missing)}")
    if detected_years < profile_years_min:
        suggestions.append(f"Consider highlighting projects to show equivalent experience (you reported ~{detected_years} yrs).")
    if overall < 0.6:
        suggestions.append("Consider reorganizing resume: Skills section at top, use bullet points, quantify achievements.")

    return {
        "required_skills_count": len(required_skills),
        "matched_skills_count": len(matched_skills),
        "matched_skills": sorted(list(matched_skills)),
        "missing_skills": sorted(missing),
        "skill_match_ratio": round(skill_match_ratio, 3),
        "years_score": round(years_score, 3),
        "overall_score": round(overa_
