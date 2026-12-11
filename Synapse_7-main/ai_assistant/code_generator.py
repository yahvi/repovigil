"""Deterministic multi-language, full-stack, and database code generator."""

from __future__ import annotations

import re

from ai_assistant.language_detector import DetectionResult


_STATIC_EXECUTION_NOTE = (
    "> **Note:** Code below was generated statically and has **not** been executed here. "
    "Review and run it in your local environment."
)


def _extract_domain_name(prompt: str) -> str:
    lowered = prompt.casefold()
    for known in (
        "student management",
        "library management",
        "hospital management",
        "inventory management",
        "task manager",
        "e-commerce",
        "ecommerce",
        "attendance",
        "blog",
    ):
        if known in lowered:
            return known.title()
    match = re.search(r"(?i)\bbuild\s+(?:a|an)\s+(?:complete\s+)?([a-z0-9 -]{3,36}?)(?:\s+(?:system|app|application|platform|website|api))?\b", prompt)
    if match:
        cleaned = match.group(1).strip(" .:-")
        if cleaned and len(cleaned) >= 3:
            return cleaned.title()
    return "Student Management"


def generate_fullstack_blueprint(prompt: str, detection: DetectionResult) -> str:
    """Generate a full-stack architecture, directory tree, frontend, backend, DB, and Docker setup."""
    domain = _extract_domain_name(prompt)
    slug = re.sub(r"[^a-z0-9]+", "_", domain.casefold()).strip("_") or "student_management"
    entity = domain.split()[0] if domain.split() else "Item"
    entity_lower = entity.casefold()
    db_name = detection.database or "PostgreSQL"
    fe_stack = detection.framework if detection.framework in {"React", "Next.js", "Vue.js", "Angular"} else "React"
    be_stack = detection.framework if detection.framework in {"FastAPI", "Flask", "Django", "Express.js", "Spring Boot"} else "FastAPI"

    return f"""### Full-Stack Architecture: {domain} System

**Selected Stack:** Frontend (`{fe_stack}` + CSS3) · Backend (`{be_stack}`) · Database (`{db_name}`) · Deployment (`Docker`)

#### 1. Project Directory Structure
```text
{slug}/
├── frontend/
│   ├── package.json
│   └── src/
│       ├── App.jsx
│       ├── api/client.js
│       ├── components/{entity}Form.jsx
│       └── pages/{entity}Dashboard.jsx
├── backend/
│   ├── app/
│   │   ├── main.py          # App entry, CORS, middleware & router wiring
│   │   ├── models.py        # SQLAlchemy ORM models
│   │   ├── schemas.py       # Pydantic request/response validation
│   │   ├── services.py      # Business logic & CRUD service layer
│   │   ├── auth.py          # Password hashing & JWT dependency
│   │   └── routes.py        # REST controllers (/api/v1/{entity_lower}s)
│   ├── tests/
│   │   └── test_{entity_lower}_api.py
│   └── requirements.txt
├── database/
│   ├── schema.sql           # Tables, constraints & indexes
│   └── migrations/001_init.sql
├── .env.example             # Placeholder env vars only (never commit .env)
├── .gitignore
├── Dockerfile
└── docker-compose.yml
```

#### 2. Database Schema & ORM (`{db_name}`)
```sql
CREATE TABLE users (
    id SERIAL PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    email VARCHAR(160) UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    role VARCHAR(32) NOT NULL DEFAULT 'reviewer',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE {entity_lower}s (
    id SERIAL PRIMARY KEY,
    code VARCHAR(40) UNIQUE NOT NULL,
    name VARCHAR(140) NOT NULL,
    status VARCHAR(32) NOT NULL DEFAULT 'active',
    owner_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_{entity_lower}s_status ON {entity_lower}s(status);
```

#### 3. Backend Server, Validation, Auth & Error Handling (`FastAPI` + SQLAlchemy)
```python
from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

app = FastAPI(title="{domain} API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)

class {entity}Create(BaseModel):
    code: str = Field(min_length=2, max_length=40)
    name: str = Field(min_length=2, max_length=140)
    status: str = Field(default="active")

# In-memory store placeholder; swap for SQLAlchemy Session dependency in production
_STORE: list[dict] = []

@app.get("/api/v1/{entity_lower}s")
def list_records(limit: int = 20, offset: int = 0):
    return {{"items": _STORE[offset : offset + limit], "total": len(_STORE)}}

@app.post("/api/v1/{entity_lower}s", status_code=status.HTTP_201_CREATED)
def create_record(payload: {entity}Create):
    if any(row["code"] == payload.code for row in _STORE):
        raise HTTPException(status_code=409, detail="Duplicate record code")
    record = {{"id": len(_STORE) + 1, **payload.model_dump()}}
    _STORE.append(record)
    return record
```

#### 4. Frontend Component & API Integration (`React`)
```jsx
import {{ useEffect, useState }} from "react";

export default function {entity}Dashboard() {{
  const [items, setItems] = useState([]);
  const [name, setName] = useState("");
  const [code, setCode] = useState("");
  const [error, setError] = useState("");

  async function loadItems() {{
    const res = await fetch("http://localhost:8000/api/v1/{entity_lower}s");
    const data = await res.json();
    setItems(data.items || []);
  }}

  useEffect(() => {{ loadItems(); }}, []);

  async function handleSubmit(e) {{
    e.preventDefault();
    setError("");
    const res = await fetch("http://localhost:8000/api/v1/{entity_lower}s", {{
      method: "POST",
      headers: {{ "Content-Type": "application/json" }},
      body: JSON.stringify({{ code, name }}),
    }});
    if (!res.ok) {{
      const err = await res.json();
      setError(err.detail || "Failed to save record");
      return;
    }}
    setCode("");
    setName("");
    await loadItems();
  }}

  return (
    <main className="container">
      <h1>{domain}</h1>
      <form onSubmit={{handleSubmit}}>
        <input value={{code}} onChange={{(e) => setCode(e.target.value)}} placeholder="Code" required />
        <input value={{name}} onChange={{(e) => setName(e.target.value)}} placeholder="Name" required />
        <button type="submit">Add {entity}</button>
      </form>
      {{error && <p role="alert">{{error}}</p>}}
      <ul>{{items.map((row) => <li key={{row.id}}>{{row.code}} — {{row.name}}</li>)}}</ul>
    </main>
  );
}}
```

#### 5. Deployment (`Dockerfile` + `.env.example` + Setup Commands)
```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ ./backend
EXPOSE 8000
CMD ["uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

```env
# .env.example (placeholder values only)
DATABASE_URL=postgresql://app_user:CHANGE_ME@localhost:5432/{slug}
JWT_SECRET_KEY=REPLACE_WITH_RANDOM_SECRET
ALLOWED_ORIGINS=http://localhost:5173
```

**How components connect:** The React frontend submits validated JSON to FastAPI over REST (`/api/v1/{entity_lower}s`), FastAPI validates schemas via Pydantic and delegates CRUD to the SQLAlchemy service layer backed by `{db_name}`, and `.env` holds runtime secrets excluded via `.gitignore`.

{_STATIC_EXECUTION_NOTE}"""


def generate_database_guidance(prompt: str, detection: DetectionResult) -> str:
    """Generate database schema, ER summary, optimized queries, ORM/driver setup, and safety notes."""
    db = detection.database or "PostgreSQL"
    lowered = prompt.casefold()

    if db == "MongoDB":
        return f"""### Database Assistant: MongoDB Design & Optimization

**ER / Document Model:** Embed 1-to-few attributes (e.g., `profile`) and reference 1-to-many collections via `ObjectId` (`department_id`).

```javascript
// Collection schema validation + index setup
db.createCollection("students", {{
  validator: {{
    $jsonSchema: {{
      bsonType: "object",
      required: ["rollNo", "email", "departmentId"],
      properties: {{
        rollNo: {{ bsonType: "string" }},
        email: {{ bsonType: "string" }},
        departmentId: {{ bsonType: "objectId" }},
        gpa: {{ bsonType: "double", minimum: 0, maximum: 10 }}
      }}
    }}
  }}
}});
db.students.createIndex({{ rollNo: 1 }}, {{ unique: true }});
db.students.createIndex({{ departmentId: 1, gpa: -1 }});
```

```python
import os
from pymongo import MongoClient

# Read URI from environment variable — never hardcode credentials
client = MongoClient(os.environ["MONGODB_URI"], serverSelectionTimeoutMS=5000)
db = client["campus_db"]
top_students = list(
    db.students.find({{"gpa": {{"$gte": 8.0}}}}, {{"_id": 0, "rollNo": 1, "gpa": 1}})
    .sort("gpa", -1)
    .limit(20)
)
```

{_STATIC_EXECUTION_NOTE}"""

    if db == "Redis":
        return f"""### Database Assistant: Redis Caching & Rate-Limit Patterns

```python
import json
import os
import redis

client = redis.Redis.from_url(os.environ["REDIS_URL"], decode_responses=True)

# Cache-aside pattern with TTL (prevents stale unbounded memory)
def get_cached_profile(user_id: str, loader):
    key = f"profile:{{user_id}}"
    cached = client.get(key)
    if cached:
        return json.loads(cached)
    data = loader(user_id)
    client.setex(key, 300, json.dumps(data))
    return data
```

{_STATIC_EXECUTION_NOTE}"""

    if db == "Firebase":
        return f"""### Database Assistant: Firebase Firestore Structure & Security Rules

- **Collections:** `users/{{uid}}` and `projects/{{projectId}}` (denormalize `ownerUid` on each document for rule checks).
- **Indexes:** Create composite index on `(ownerUid ASC, updatedAt DESC)` for filtered timeline queries.

```javascript
// Firestore Security Rules (always enforce auth & ownership)
rules_version = '2';
service cloud.firestore {{
  match /databases/{{database}}/documents {{
    match /projects/{{projectId}} {{
      allow read, update, delete: if request.auth != null
        && resource.data.ownerUid == request.auth.uid;
      allow create: if request.auth != null
        && request.resource.data.ownerUid == request.auth.uid;
    }}
  }}
}}
```

{_STATIC_EXECUTION_NOTE}"""

    # Relational SQL (PostgreSQL, MySQL, SQLite, SQL Server)
    auto_pk = {
        "PostgreSQL": "SERIAL PRIMARY KEY",
        "MySQL": "INT AUTO_INCREMENT PRIMARY KEY",
        "SQLite": "INTEGER PRIMARY KEY AUTOINCREMENT",
        "SQL Server": "INT IDENTITY(1,1) PRIMARY KEY",
    }[db]

    param_placeholder = "%s" if db in {"PostgreSQL", "MySQL"} else "?"
    if "optimi" in lowered or "slow" in lowered:
        opt_note = (
            "- Avoid `SELECT *`; project only needed columns.\n"
            "- Replace leading-wildcard `LIKE '%term%'` with indexed equality or full-text search.\n"
            "- Use `EXPLAIN ANALYZE` (PostgreSQL) / `EXPLAIN` (MySQL) to verify index usage."
        )
    else:
        opt_note = (
            "- Composite index `idx_enrollments_student_course` prevents full table scans on joins.\n"
            "- Foreign keys enforce referential integrity across `departments -> students -> enrollments`."
        )

    return f"""### Database Assistant: {db} Schema, CRUD & Optimization

**ER Relationships:** `departments (1) ──< students (N)` and `students (N) ──< enrollments >── (N) courses`.

```sql
CREATE TABLE departments (
    id {auto_pk},
    code VARCHAR(16) NOT NULL UNIQUE,
    name VARCHAR(100) NOT NULL
);

CREATE TABLE students (
    id {auto_pk},
    roll_no VARCHAR(32) NOT NULL UNIQUE,
    full_name VARCHAR(120) NOT NULL,
    email VARCHAR(160) NOT NULL UNIQUE,
    department_id INT NOT NULL REFERENCES departments(id),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_students_department ON students(department_id);

-- Parameterized read query (never string-concatenate user input)
SELECT s.roll_no, s.full_name, d.name AS department
FROM students s
JOIN departments d ON d.id = s.department_id
WHERE d.code = {param_placeholder}
ORDER BY s.full_name ASC;
```

**Optimization & Migration Guidance:**
{opt_note}
- Use Alembic (Python), Prisma, or Flyway for versioned schema migrations, and keep DB URLs in `.env` (`DATABASE_URL=`), never hardcoded in source files.

{_STATIC_EXECUTION_NOTE}"""


def _topic_algorithm_snippet(prompt: str, lang: str) -> tuple[str, str, str] | None:
    """Return (title, fence_lang, code) for common DSA / OOP / testing requests when Python/Java/C++/JS."""
    lowered = prompt.casefold()
    if "binary search" in lowered:
        if lang == "Java":
            return (
                "Binary Search in Java",
                "java",
                """public class BinarySearch {
    public static int search(int[] nums, int target) {
        int left = 0, right = nums.length - 1;
        while (left <= right) {
            int mid = left + (right - left) / 2;
            if (nums[mid] == target) return mid;
            if (nums[mid] < target) left = mid + 1;
            else right = mid - 1;
        }
        return -1;
    }

    public static void main(String[] args) {
        int[] arr = {2, 5, 8, 12, 16, 23};
        System.out.println(search(arr, 16)); // 4
    }
}""",
            )
        if lang == "C++":
            return (
                "Binary Search in C++",
                "cpp",
                """#include <iostream>
#include <vector>

int binarySearch(const std::vector<int>& nums, int target) {
    int left = 0, right = static_cast<int>(nums.size()) - 1;
    while (left <= right) {
        int mid = left + (right - left) / 2;
        if (nums[mid] == target) return mid;
        if (nums[mid] < target) left = mid + 1;
        else right = mid - 1;
    }
    return -1;
}

int main() {
    std::vector<int> arr = {2, 5, 8, 12, 16, 23};
    std::cout << binarySearch(arr, 16) << "\\n";
    return 0;
}""",
            )
        return (
            "Binary Search in Python",
            "python",
            """def binary_search(nums: list[int], target: int) -> int:
    \"\"\"Return index of target in sorted list nums, or -1 if absent. O(log n) time.\"\"\"
    left, right = 0, len(nums) - 1
    while left <= right:
        mid = left + (right - left) // 2
        if nums[mid] == target:
            return mid
        if nums[mid] < target:
            left = mid + 1
        else:
            right = mid - 1
    return -1


if __name__ == "__main__":
    print(binary_search([2, 5, 8, 12, 16, 23], 16))  # 4""",
        )

    if "oop" in lowered or "object-oriented" in lowered or "class" in lowered:
        if lang == "Java":
            return (
                "OOP Encapsulation & Inheritance in Java",
                "java",
                """abstract class Account {
    private final String owner;
    private double balance;

    protected Account(String owner, double initialBalance) {
        this.owner = owner;
        this.balance = Math.max(0.0, initialBalance);
    }

    public void deposit(double amount) {
        if (amount <= 0) throw new IllegalArgumentException("Amount must be positive");
        balance += amount;
    }

    public double getBalance() { return balance; }
    public String getOwner() { return owner; }
    public abstract double calculateInterest();
}

class SavingsAccount extends Account {
    private final double rate;
    public SavingsAccount(String owner, double balance, double rate) {
        super(owner, balance);
        this.rate = rate;
    }
    @Override
    public double calculateInterest() { return getBalance() * rate; }
}""",
            )
        if lang == "Python":
            return (
                "OOP Dataclass & Polymorphism in Python",
                "python",
                """from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class Account(ABC):
    owner: str
    _balance: float = 0.0

    def deposit(self, amount: float) -> None:
        if amount <= 0:
            raise ValueError("Deposit must be positive")
        self._balance += amount

    @property
    def balance(self) -> float:
        return self._balance

    @abstractmethod
    def calculate_interest(self) -> float:
        ...


@dataclass
class SavingsAccount(Account):
    annual_rate: float = 0.04

    def calculate_interest(self) -> float:
        return round(self.balance * self.annual_rate, 2)""",
            )
    return None


_LANGUAGE_TEMPLATES: dict[str, tuple[str, str, str]] = {
    "Python": (
        "python",
        """from dataclasses import dataclass


@dataclass(frozen=True)
class TaskItem:
    title: str
    priority: int = 1


def sort_tasks(tasks: list[TaskItem]) -> list[TaskItem]:
    \"\"\"Sort tasks by highest priority first, then title.\"\"\"
    return sorted(tasks, key=lambda item: (-item.priority, item.title.casefold()))


if __name__ == "__main__":
    sample = [TaskItem("Write tests", 2), TaskItem("Update README", 1)]
    print(sort_tasks(sample))""",
        "Run with `python main.py` (Python 3.10+, standard library only).",
    ),
    "Java": (
        "java",
        """import java.util.List;

public class Main {
    public record TaskItem(String title, int priority) {}

    public static List<TaskItem> highPriority(List<TaskItem> tasks, int minPriority) {
        return tasks.stream()
                .filter(t -> t.priority() >= minPriority)
                .toList();
    }

    public static void main(String[] args) {
        var tasks = List.of(new TaskItem("Add .gitignore", 3), new TaskItem("Docs", 1));
        System.out.println(highPriority(tasks, 2));
    }
}""",
        "Compile and run with `javac Main.java && java Main` (JDK 17+).",
    ),
    "C": (
        "c",
        """#include <stdio.h>

int sum_array(const int *arr, size_t len) {
    int total = 0;
    for (size_t i = 0; i < len; ++i) {
        total += arr[i];
    }
    return total;
}

int main(void) {
    int values[] = {10, 20, 30, 40};
    printf("Sum = %d\\n", sum_array(values, sizeof(values) / sizeof(values[0])));
    return 0;
}""",
        "Compile with `gcc -Wall -Wextra -std=c11 main.c -o app && ./app`.",
    ),
    "C++": (
        "cpp",
        """#include <iostream>
#include <numeric>
#include <vector>

int main() {
    std::vector<int> scores{85, 92, 78, 95};
    double average = std::accumulate(scores.begin(), scores.end(), 0.0) / scores.size();
    std::cout << "Average score: " << average << "\\n";
    return 0;
}""",
        "Compile with `g++ -std=c++17 -Wall -Wextra main.cpp -o app && ./app`.",
    ),
    "C#": (
        "csharp",
        """using System;
using System.Linq;

record ProjectCheck(string Name, bool Passed);

class Program {
    static void Main() {
        var checks = new[] {
            new ProjectCheck("README", true),
            new ProjectCheck("Tests", false),
        };
        Console.WriteLine($"Passed: {checks.Count(c => c.Passed)}/{checks.Length}");
    }
}""",
        "Run inside a .NET project using `dotnet run` (.NET 8+).",
    ),
    "JavaScript": (
        "javascript",
        """export function summarizeChecks(checks) {
  if (!Array.isArray(checks)) {
    throw new TypeError("checks must be an array");
  }
  const passed = checks.filter((c) => Boolean(c.passed)).length;
  return { total: checks.length, passed, failed: checks.length - passed };
}

console.log(summarizeChecks([{ name: "README", passed: true }, { name: "Tests", passed: false }]));""",
        "Run with `node index.mjs` (Node.js 18+).",
    ),
    "TypeScript": (
        "typescript",
        """export interface CheckResult {
  name: string;
  severity: "Critical" | "High" | "Medium" | "Low";
}

export function groupBySeverity(items: CheckResult[]): Record<string, number> {
  return items.reduce<Record<string, number>>((acc, item) => {
    acc[item.severity] = (acc[item.severity] ?? 0) + 1;
    return acc;
  }, {});
}""",
        "Install TypeScript (`npm i -D typescript`) and compile with `npx tsc --noEmit`.",
    ),
    "PHP": (
        "php",
        """<?php
declare(strict_types=1);

function slugify(string $text): string {
    $lower = strtolower(trim($text));
    return preg_replace('/[^a-z0-9]+/', '-', $lower) ?? '';
}

echo slugify("Repo Health Checker") . PHP_EOL;""",
        "Run with `php index.php` (PHP 8.1+).",
    ),
    "Go": (
        "go",
        """package main

import (
\t"fmt"
\t"strings"
)

func IsEnvPath(path string) bool {
\tbase := strings.ToLower(path)
\treturn base == ".env" || (strings.HasPrefix(base, ".env.") && base != ".env.example")
}

func main() {
\tfmt.Println(".env:", IsEnvPath(".env"), ".env.example:", IsEnvPath(".env.example"))
}""",
        "Run with `go run main.go` (Go 1.21+).",
    ),
    "Rust": (
        "rust",
        """fn count_errors(severities: &[&str]) -> usize {
    severities.iter().filter(|&&s| s == "Critical" || s == "High").count()
}

fn main() {
    let items = ["Critical", "Medium", "High", "Low"];
    println!("Urgent findings: {}", count_errors(&items));
}""",
        "Compile and run with `rustc main.rs && ./main` (or `cargo run`).",
    ),
    "Ruby": (
        "ruby",
        """def summarize_findings(findings)
  findings.group_by { |f| f[:severity] }.transform_values(&:count)
end

puts summarize_findings([{ severity: "Critical" }, { severity: "Low" }])""",
        "Run with `ruby main.rb` (Ruby 3.0+).",
    ),
    "Kotlin": (
        "kotlin",
        """data class Finding(val title: String, val severity: String)

fun main() {
    val findings = listOf(Finding("Tracked .env", "Critical"), Finding("Missing tests", "Low"))
    findings.sortedBy { if (it.severity == "Critical") 0 else 1 }.forEach(::println)
}""",
        "Compile and run with `kotlinc Main.kt -include-runtime -d app.jar && java -jar app.jar`.",
    ),
    "Swift": (
        "swift",
        """struct Finding {
    let title: String
    let severity: String
}

let list = [Finding(title: "Missing README", severity: "Medium")]
print("Total findings:", list.count)""",
        "Run with `swift main.swift` (Swift 5.9+).",
    ),
    "Dart": (
        "dart",
        """class RepoFile {
  final String path;
  final int bytes;
  const RepoFile(this.path, this.bytes);
  double get sizeMiB => bytes / (1024 * 1024);
}

void main() {
  const sample = RepoFile('data/export.csv', 2097152);
  print('${sample.path}: ${sample.sizeMiB.toStringAsFixed(2)} MiB');
}""",
        "Run with `dart run main.dart`.",
    ),
    "R": (
        "r",
        """sizes_bytes <- c(15360, 204800, 15728640)
sizes_mib <- sizes_bytes / (1024 * 1024)
oversized <- sizes_mib[sizes_mib > 1.0]
print(oversized)""",
        "Run with `Rscript analyze.R`.",
    ),
    "MATLAB": (
        "matlab",
        """sizesBytes = [15360, 204800, 15728640];
sizesMiB = sizesBytes / (1024 * 1024);
oversizedIdx = find(sizesMiB > 1.0);
disp(sizesMiB(oversizedIdx));""",
        "Run in MATLAB or Octave (`octave script.m`).",
    ),
    "SQL": (
        "sql",
        """SELECT severity, COUNT(*) AS finding_count
FROM scan_findings
GROUP BY severity
ORDER BY CASE severity
    WHEN 'Critical' THEN 1
    WHEN 'High' THEN 2
    WHEN 'Medium' THEN 3
    WHEN 'Low' THEN 4
    ELSE 5
END;""",
        "Execute against PostgreSQL, MySQL, or SQLite.",
    ),
    "Bash": (
        "bash",
        """#!/usr/bin/env bash
set -euo pipefail
TARGET_DIR="${1:-.}"
echo "Checking $TARGET_DIR for .env paths (names only)..."
find "$TARGET_DIR" -maxdepth 3 -name ".env*" ! -name ".env.example" -print""",
        "Make executable (`chmod +x check.sh`) and run `./check.sh .`.",
    ),
    "PowerShell": (
        "powershell",
        """param([string]$TargetDir = ".")
Get-ChildItem -Path $TargetDir -Recurse -File -Filter ".env*" |
    Where-Object { $_.Name -ne ".env.example" } |
    Select-Object FullName, Length""",
        "Run in PowerShell: `.\\check.ps1 -TargetDir .`.",
    ),
    "HTML5": (
        "html",
        """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Project Card</title>
</head>
<body>
  <main class="card">
    <h1>Repository Health Summary</h1>
    <p>Accessible semantic HTML5 structure.</p>
  </main>
</body>
</html>""",
        "Open `index.html` directly in any modern browser.",
    ),
    "CSS3": (
        "css",
        """.glass-panel {
  padding: 1.25rem;
  border-radius: 14px;
  background: rgba(18, 11, 17, 0.78);
  border: 1px solid rgba(255, 255, 255, 0.12);
  backdrop-filter: blur(16px);
}""",
        "Link inside your HTML `<head>` via `<link rel=\"stylesheet\" href=\"styles.css\" />`.",
    ),
    "React": (
        "jsx",
        """import { useState } from "react";

export function RepoChecklist({ initialItems = [] }) {
  const [items, setItems] = useState(initialItems);
  const [label, setLabel] = useState("");

  function addItem(e) {
    e.preventDefault();
    if (!label.trim()) return;
    setItems((prev) => [...prev, { id: Date.now(), label: label.trim(), done: false }]);
    setLabel("");
  }

  return (
    <section>
      <form onSubmit={addItem}>
        <input value={label} onChange={(e) => setLabel(e.target.value)} placeholder="New check..." />
        <button type="submit">Add</button>
      </form>
      <ul>{items.map((it) => <li key={it.id}>{it.label}</li>)}</ul>
    </section>
  );
}""",
        "Install React (`npm create vite@latest my-app -- --template react`) and run `npm run dev`.",
    ),
    "Next.js": (
        "tsx",
        """import Link from "next/link";

export default function HomePage() {
  return (
    <main className="mx-auto max-w-3xl p-8">
      <h1 className="text-3xl font-bold">Repo Health Portal</h1>
      <p className="mt-2 text-slate-400">Next.js App Router starter page.</p>
      <Link href="/dashboard" className="mt-4 inline-block underline">Open Dashboard</Link>
    </main>
  );
}""",
        "Create via `npx create-next-app@latest` and run `npm run dev`.",
    ),
    "Vue.js": (
        "vue",
        """<script setup>
import { ref } from "vue";
const thresholdMiB = ref(1.0);
</script>

<template>
  <label>
    Large-file threshold (MiB):
    <input v-model.number="thresholdMiB" type="number" step="0.25" min="0.1" />
  </label>
</template>""",
        "Scaffold with `npm create vue@latest` and run `npm run dev`.",
    ),
    "Angular": (
        "typescript",
        """import { Component } from "@angular/core";

@Component({
  selector: "app-health-badge",
  standalone: true,
  template: `<span class="badge">{{ status }}</span>`,
})
export class HealthBadgeComponent {
  status = "Ready";
}""",
        "Generate with Angular CLI (`ng new app && ng serve`).",
    ),
    "Flutter": (
        "dart",
        """import 'package:flutter/material.dart';

class HealthCard extends StatelessWidget {
  final String title;
  final String status;
  const HealthCard({super.key, required this.title, required this.status});

  @override
  Widget build(BuildContext context) {
    return Card(
      child: ListTile(title: Text(title), trailing: Text(status)),
    );
  }
}""",
        "Run with `flutter pub get && flutter run`.",
    ),
    "React Native": (
        "jsx",
        """import { SafeAreaView, Text, View } from "react-native";

export default function StatusScreen() {
  return (
    <SafeAreaView style={{ flex: 1, padding: 20 }}>
      <View><Text style={{ fontSize: 20, fontWeight: "700" }}>Repo Health Mobile</Text></View>
    </SafeAreaView>
  );
}""",
        "Create with `npx create-expo-app@latest` and run `npx expo start`.",
    ),
}


def generate_code_response(prompt: str, detection: DetectionResult, mode_id: str) -> str:
    """Generate code and technical explanation tailored to language, framework, or mode."""
    lowered = prompt.casefold()

    if mode_id == "fullstack_dev" or any(
        kw in lowered for kw in ("full-stack", "fullstack", "full stack", "complete student management", "end-to-end system")
    ):
        return generate_fullstack_blueprint(prompt, detection)

    if mode_id == "database_dev" or (
        detection.database and any(kw in lowered for kw in ("schema", "database", "sql", "query", "table", "er diagram", "migration", "orm", "redis", "mongo", "firebase"))
    ):
        return generate_database_guidance(prompt, detection)

    target_lang = detection.framework if detection.framework in _LANGUAGE_TEMPLATES else detection.language
    if target_lang not in _LANGUAGE_TEMPLATES:
        target_lang = "Python"

    algo = _topic_algorithm_snippet(prompt, target_lang)
    if algo:
        title, fence, code = algo
        setup = _LANGUAGE_TEMPLATES.get(target_lang, _LANGUAGE_TEMPLATES["Python"])[2]
        return f"""### {title}

```{fence}
{code}
```

**Setup & Run:** {setup}

{_STATIC_EXECUTION_NOTE}"""

    if "test" in lowered or "unittest" in lowered or "pytest" in lowered:
        return f"""### Automated Unit Tests ({target_lang})

```python
import unittest


def calculate_mib(num_bytes: int) -> float:
    if num_bytes < 0:
        raise ValueError("num_bytes cannot be negative")
    return num_bytes / (1024 * 1024)


class SizeHelperTests(unittest.TestCase):
    def test_exact_one_mib(self):
        self.assertEqual(calculate_mib(1024 * 1024), 1.0)

    def test_negative_raises(self):
        with self.assertRaises(ValueError):
            calculate_mib(-1)


if __name__ == "__main__":
    unittest.main()
```

**Setup & Run:** `python -m unittest discover -s tests -v` (or `pytest -v`).

{_STATIC_EXECUTION_NOTE}"""

    fence, code, setup = _LANGUAGE_TEMPLATES[target_lang]
    return f"""### {target_lang} Implementation

```{fence}
{code}
```

**Setup & Dependencies:** {setup}

{_STATIC_EXECUTION_NOTE}"""
