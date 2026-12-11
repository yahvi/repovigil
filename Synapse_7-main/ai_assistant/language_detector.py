"""Language, framework, and database detection across supported tech stacks."""

from __future__ import annotations

import re
from dataclasses import dataclass


PROGRAMMING_LANGUAGES: tuple[str, ...] = (
    "Python",
    "Java",
    "C",
    "C++",
    "C#",
    "JavaScript",
    "TypeScript",
    "PHP",
    "Go",
    "Rust",
    "Ruby",
    "Kotlin",
    "Swift",
    "Dart",
    "R",
    "MATLAB",
    "SQL",
    "Bash",
    "PowerShell",
)

WEB_TECHNOLOGIES: tuple[str, ...] = (
    "HTML5",
    "CSS3",
    "JavaScript",
    "TypeScript",
    "React",
    "Next.js",
    "Angular",
    "Vue.js",
    "Tailwind CSS",
    "Bootstrap",
)

BACKEND_FRAMEWORKS: tuple[str, ...] = (
    "Flask",
    "Django",
    "FastAPI",
    "Node.js",
    "Express.js",
    "Spring Boot",
    "ASP.NET Core",
    "Laravel",
    "Ruby on Rails",
)

MOBILE_FRAMEWORKS: tuple[str, ...] = (
    "Flutter",
    "React Native",
    "Android Kotlin",
    "iOS Swift",
)

DATABASES: tuple[str, ...] = (
    "PostgreSQL",
    "MySQL",
    "SQLite",
    "MongoDB",
    "Firebase",
    "Redis",
    "SQL Server",
)

_EXT_MAP: dict[str, str] = {
    ".py": "Python",
    ".java": "Java",
    ".c": "C",
    ".h": "C",
    ".cpp": "C++",
    ".cc": "C++",
    ".hpp": "C++",
    ".cs": "C#",
    ".js": "JavaScript",
    ".jsx": "React",
    ".ts": "TypeScript",
    ".tsx": "React",
    ".php": "PHP",
    ".go": "Go",
    ".rs": "Rust",
    ".rb": "Ruby",
    ".kt": "Kotlin",
    ".swift": "Swift",
    ".dart": "Dart",
    ".r": "R",
    ".m": "MATLAB",
    ".sql": "SQL",
    ".sh": "Bash",
    ".bash": "Bash",
    ".ps1": "PowerShell",
    ".html": "HTML5",
    ".css": "CSS3",
}

_CANONICAL_LOOKUP: dict[str, str] = {
    item.casefold(): item
    for item in (
        *PROGRAMMING_LANGUAGES,
        *WEB_TECHNOLOGIES,
        *BACKEND_FRAMEWORKS,
        *MOBILE_FRAMEWORKS,
        *DATABASES,
    )
}
_CANONICAL_LOOKUP.update(
    {
        "py": "Python",
        "python3": "Python",
        "cpp": "C++",
        "c plus plus": "C++",
        "csharp": "C#",
        "c sharp": "C#",
        "js": "JavaScript",
        "ts": "TypeScript",
        "nextjs": "Next.js",
        "next": "Next.js",
        "vue": "Vue.js",
        "tailwind": "Tailwind CSS",
        "express": "Express.js",
        "node": "Node.js",
        "springboot": "Spring Boot",
        "spring": "Spring Boot",
        "aspnet": "ASP.NET Core",
        "rails": "Ruby on Rails",
        "postgres": "PostgreSQL",
        "mssql": "SQL Server",
        "mongo": "MongoDB",
        "shell": "Bash",
    }
)


@dataclass(frozen=True)
class DetectionResult:
    """Detected language, framework, database, and confidence signal."""

    language: str
    framework: str | None
    database: str | None
    source: str  # "manual", "filename", "code_syntax", "prompt", "default"


def normalize_language(raw: str | None) -> str | None:
    """Normalize a manually supplied language or framework name."""
    if not raw or raw.strip().casefold() in {"auto", "automatic", ""}:
        return None
    key = raw.strip().casefold()
    return _CANONICAL_LOOKUP.get(key, raw.strip())


def detect_from_code(code: str) -> str | None:
    """Heuristically identify programming language from source code syntax."""
    if not code or not code.strip():
        return None
    s = code
    if re.search(r"^\s*(?:def\s+\w+\s*\(|import\s+\w+|from\s+\w+\s+import\b|elif\s+)", s, re.M):
        return "Python"
    if re.search(r"\bpublic\s+class\s+\w+|System\.out\.println\s*\(", s):
        return "Java"
    if re.search(r"#include\s*<iostream>|std::cout|std::vector", s):
        return "C++"
    if re.search(r"#include\s*<stdio\.h>|\bprintf\s*\(", s):
        return "C"
    if re.search(r"\busing\s+System;|Console\.WriteLine\s*\(", s):
        return "C#"
    if re.search(r"^\s*package\s+main\b|\bfmt\.Println\s*\(|\bfunc\s+\w+\s*\(", s, re.M):
        return "Go"
    if re.search(r"\bfn\s+main\s*\(|\bprintln!\s*\(|\blet\s+mut\s+", s):
        return "Rust"
    if re.search(r"<\?php|\$\w+\s*=", s):
        return "PHP"
    if re.search(r"\bfun\s+main\s*\(|\bval\s+\w+\s*[:=]", s):
        return "Kotlin"
    if re.search(r"\bimport\s+Swift\b|\bfunc\s+\w+\(.*\)\s*->", s):
        return "Swift"
    if re.search(r"\bvoid\s+main\s*\(\s*\)|import\s+'package:flutter", s):
        return "Dart"
    if re.search(r"(?i)\bSELECT\b.+\bFROM\b|\bCREATE\s+TABLE\b|\bINSERT\s+INTO\b", s, re.S):
        return "SQL"
    if re.search(r"\binterface\s+\w+\s*\{|:\s*(?:string|number|boolean)\b", s):
        return "TypeScript"
    if re.search(r"\bimport\s+React\b|useState\s*\(|return\s*\(\s*<\w+", s):
        return "React"
    if re.search(r"\bconst\s+\w+\s*=|\bfunction\s+\w+\s*\(|console\.log\s*\(", s):
        return "JavaScript"
    if re.search(r"<!DOCTYPE\s+html>|<html\b|<div\b", s, re.I):
        return "HTML5"
    if re.search(r"^\s*#!\s*/bin/(?:ba)?sh\b", s, re.M):
        return "Bash"
    if re.search(r"\bWrite-Host\b|\$\w+\s*=|\bGet-ChildItem\b", s):
        return "PowerShell"
    if re.search(r"\bdef\s+\w+\s*\n|\bputs\s+['\"]", s):
        return "Ruby"
    return None


def detect_tech_context(
    prompt: str = "",
    code: str = "",
    filename: str | None = None,
    manual_language: str | None = None,
) -> DetectionResult:
    """Detect language, framework, and database from manual choice, filename, code, or prompt."""
    normalized_manual = normalize_language(manual_language)
    text_lower = prompt.casefold()

    detected_fw: str | None = None
    for fw in (
        "FastAPI",
        "Flask",
        "Django",
        "Spring Boot",
        "Express.js",
        "ASP.NET Core",
        "Laravel",
        "Ruby on Rails",
        "Next.js",
        "React Native",
        "React",
        "Angular",
        "Vue.js",
        "Tailwind CSS",
        "Bootstrap",
        "Flutter",
        "Android Kotlin",
        "iOS Swift",
        "Node.js",
    ):
        if re.search(rf"\b{re.escape(fw.casefold())}\b", text_lower) or (
            fw == "Express.js" and re.search(r"\bexpress\b", text_lower)
        ) or (fw == "Vue.js" and re.search(r"\bvue\b", text_lower)) or (
            fw == "Next.js" and re.search(r"\bnext\.?js\b", text_lower)
        ) or (fw == "Node.js" and re.search(r"\bnode\.?js\b", text_lower)):
            detected_fw = fw
            break

    detected_db: str | None = None
    for db in DATABASES:
        if re.search(rf"\b{re.escape(db.casefold())}\b", text_lower) or (
            db == "PostgreSQL" and re.search(r"\bpostgres\b", text_lower)
        ) or (db == "MongoDB" and re.search(r"\bmongo\b", text_lower)):
            detected_db = db
            break

    if normalized_manual:
        return DetectionResult(normalized_manual, detected_fw, detected_db, "manual")

    if filename:
        for ext, lang in _EXT_MAP.items():
            if filename.casefold().endswith(ext):
                return DetectionResult(lang, detected_fw, detected_db, "filename")

    code_lang = detect_from_code(code)
    if code_lang:
        return DetectionResult(code_lang, detected_fw, detected_db, "code_syntax")

    # Prompt keyword match across languages
    for lang in PROGRAMMING_LANGUAGES:
        if lang == "C":
            if re.search(r"\bin\s+c\b|\bc\s+program\b|\bc\s+language\b", text_lower):
                return DetectionResult("C", detected_fw, detected_db, "prompt")
        elif lang == "R":
            if re.search(r"\bin\s+r\b|\br\s+language\b|\br\s+script\b", text_lower):
                return DetectionResult("R", detected_fw, detected_db, "prompt")
        elif lang == "C++":
            if "c++" in text_lower or "cpp" in text_lower:
                return DetectionResult("C++", detected_fw, detected_db, "prompt")
        elif lang == "C#":
            if "c#" in text_lower or "csharp" in text_lower:
                return DetectionResult("C#", detected_fw, detected_db, "prompt")
        elif re.search(rf"\b{re.escape(lang.casefold())}\b", text_lower):
            return DetectionResult(lang, detected_fw, detected_db, "prompt")

    if detected_fw in {"FastAPI", "Flask", "Django"}:
        return DetectionResult("Python", detected_fw, detected_db, "prompt")
    if detected_fw in {"React", "Next.js", "Express.js", "Node.js", "Vue.js", "React Native"}:
        return DetectionResult("JavaScript", detected_fw, detected_db, "prompt")
    if detected_fw == "Angular":
        return DetectionResult("TypeScript", detected_fw, detected_db, "prompt")
    if detected_fw == "Spring Boot":
        return DetectionResult("Java", detected_fw, detected_db, "prompt")
    if detected_fw == "ASP.NET Core":
        return DetectionResult("C#", detected_fw, detected_db, "prompt")
    if detected_fw == "Laravel":
        return DetectionResult("PHP", detected_fw, detected_db, "prompt")
    if detected_fw == "Ruby on Rails":
        return DetectionResult("Ruby", detected_fw, detected_db, "prompt")
    if detected_fw == "Flutter":
        return DetectionResult("Dart", detected_fw, detected_db, "prompt")
    if detected_db and detected_db != "Redis" and detected_db != "MongoDB" and detected_db != "Firebase":
        return DetectionResult("SQL", detected_fw, detected_db, "prompt")

    return DetectionResult("Python", detected_fw, detected_db, "default")
