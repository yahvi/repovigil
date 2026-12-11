"""Static AST & rule-based debugger, code reviewer, and line-by-line explainer."""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass

from ai_assistant.language_detector import DetectionResult
from ai_assistant.security import redact_secrets


@dataclass(frozen=True)
class CodeIssue:
    """Structured debugging or code-review finding."""

    severity: str
    description: str
    root_cause: str
    affected_code: str
    corrected_code: str
    explanation: str
    prevention: str


def _analyze_python_ast(code: str) -> list[CodeIssue]:
    issues: list[CodeIssue] = []
    lines = code.splitlines()

    def line_slice(lineno: int) -> str:
        if 1 <= lineno <= len(lines):
            return lines[lineno - 1].strip()
        return f"Line {lineno}"

    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        bad_line = line_slice(exc.lineno or 1)
        issues.append(
            CodeIssue(
                severity="Critical",
                description=f"Python SyntaxError on line {exc.lineno or 1}: {exc.msg}",
                root_cause="Invalid Python grammar (e.g., missing colon, unclosed bracket/quote, or bad indentation).",
                affected_code=bad_line,
                corrected_code="# Verify matching parentheses/quotes and trailing ':' on control/def headers",
                explanation="Python cannot compile or run the module until syntax errors are fixed.",
                prevention="Run `python -m py_compile <file>` or enable editor linting before committing.",
            )
        )
        return issues

    seen_funcs: dict[str, int] = {}

    for node in ast.walk(tree):
        # 1. Mutable default arguments
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if node.name in seen_funcs:
                issues.append(
                    CodeIssue(
                        severity="High",
                        description=f"Duplicate function definition `{node.name}` on line {node.lineno}",
                        root_cause=f"`{node.name}` was already defined on line {seen_funcs[node.name]} and silently overwrites it.",
                        affected_code=line_slice(node.lineno),
                        corrected_code=f"# Rename or merge `{node.name}` with its earlier definition",
                        explanation="Redefining a function in the same scope discards the earlier implementation.",
                        prevention="Keep helper names unique and organize shared helpers cleanly.",
                    )
                )
            else:
                seen_funcs[node.name] = node.lineno

            for default in (*node.args.defaults, *node.args.kw_defaults):
                if isinstance(default, (ast.List, ast.Dict, ast.Set)):
                    issues.append(
                        CodeIssue(
                            severity="High",
                            description=f"Mutable default argument in `{node.name}` (line {node.lineno})",
                            root_cause="Default lists/dicts/sets are evaluated once at function definition and shared across calls.",
                            affected_code=line_slice(node.lineno),
                            corrected_code=f"def {node.name}(items=None):\n    items = [] if items is None else items",
                            explanation="Mutating a default container leaks state between independent function calls.",
                            prevention="Always default mutable parameters to `None` and initialize inside the function body.",
                        )
                    )

        # 2. Bare except
        if isinstance(node, ast.ExceptHandler) and node.type is None:
            issues.append(
                CodeIssue(
                    severity="Medium",
                    description=f"Bare `except:` clause on line {node.lineno}",
                    root_cause="Catching everything intercepts KeyboardInterrupt, SystemExit, and hides real bugs.",
                    affected_code=line_slice(node.lineno),
                    corrected_code="except ValueError as exc:  # catch specific expected exceptions",
                    explanation="Masking unexpected exceptions makes debugging runtime failures much harder.",
                    prevention="Catch narrow exception types (`OSError`, `ValueError`, etc.).",
                )
            )

        # 3. Dangerous eval / exec / shell=True
        if isinstance(node, ast.Call):
            func_name = ""
            if isinstance(node.func, ast.Name):
                func_name = node.func.id
            elif isinstance(node.func, ast.Attribute):
                func_name = node.func.attr

            if func_name in {"eval", "exec"}:
                issues.append(
                    CodeIssue(
                        severity="Critical",
                        description=f"Unsafe dynamic code execution `{func_name}()` on line {node.lineno}",
                        root_cause=f"`{func_name}()` executes arbitrary strings as Python code.",
                        affected_code=line_slice(node.lineno),
                        corrected_code="# Use ast.literal_eval() for literals or explicit dispatch tables instead",
                        explanation="If untrusted input reaches `eval`/`exec`, attackers can execute arbitrary code.",
                        prevention="Never pass user or repository data to `eval()` or `exec()`.",
                    )
                )
            for kw in node.keywords:
                if kw.arg == "shell" and isinstance(kw.value, ast.Constant) and kw.value.value is True:
                    issues.append(
                        CodeIssue(
                            severity="High",
                            description=f"`subprocess` called with `shell=True` on line {node.lineno}",
                            root_cause="Invoking a shell allows command injection if arguments include user input.",
                            affected_code=line_slice(node.lineno),
                            corrected_code='subprocess.run(["git", "status"], check=True, shell=False)',
                            explanation="Passing an argument list with `shell=False` prevents shell metacharacter interpretation.",
                            prevention="Always pass command arguments as a list and keep `shell=False`.",
                        )
                    )

        # 4. Comparison with None / True / False using == instead of is
        if isinstance(node, ast.Compare):
            for op, comp in zip(node.ops, node.comparators):
                if isinstance(op, (ast.Eq, ast.NotEq)) and isinstance(comp, ast.Constant) and comp.value is None:
                    issues.append(
                        CodeIssue(
                            severity="Low",
                            description=f"Equality comparison with `None` on line {node.lineno}",
                            root_cause="Used `== None` or `!= None` instead of identity check `is None` / `is not None`.",
                            affected_code=line_slice(node.lineno),
                            corrected_code="if value is None:",
                            explanation="Custom `__eq__` implementations can behave unexpectedly with `== None`.",
                            prevention="Follow PEP 8: use `is None` and `is not None`.",
                        )
                    )

    return issues


def _analyze_generic_patterns(code: str, lang: str) -> list[CodeIssue]:
    issues: list[CodeIssue] = []
    lines = code.splitlines()

    for idx, line in enumerate(lines, start=1):
        stripped = line.strip()
        if re.search(r"(?i)(?:api_key|secret|password|token)\s*[:=]\s*['\"][^'\"]{6,}['\"]", stripped):
            issues.append(
                CodeIssue(
                    severity="Critical",
                    description=f"Hardcoded credential pattern on line {idx}",
                    root_cause="Secret value appears embedded directly in source code.",
                    affected_code=redact_secrets(stripped),
                    corrected_code='api_key = os.environ["API_KEY"]  # load from runtime env',
                    explanation="Hardcoded credentials leak whenever code is pushed or shared.",
                    prevention="Store secrets in runtime environment variables and exclude `.env` via `.gitignore`.",
                )
            )
        if re.search(r"(?i)SELECT\b.+\bFROM\b.*(\+|\bf['\"]|\.format\()", stripped):
            issues.append(
                CodeIssue(
                    severity="Critical",
                    description=f"Potential SQL injection via string concatenation on line {idx}",
                    root_cause="Dynamic SQL constructed with `+` or string interpolation instead of bound parameters.",
                    affected_code=stripped,
                    corrected_code='cursor.execute("SELECT id FROM users WHERE email = %s", (email,))',
                    explanation="Interpolated input can alter SQL query structure.",
                    prevention="Always use parameterized queries or ORM query builders.",
                )
            )
        if lang in {"JavaScript", "TypeScript", "React"} and "innerHTML" in stripped:
            issues.append(
                CodeIssue(
                    severity="High",
                    description=f"Direct `innerHTML` assignment on line {idx}",
                    root_cause="Injecting raw strings into `innerHTML` risks Cross-Site Scripting (XSS).",
                    affected_code=stripped,
                    corrected_code="element.textContent = untrustedText;",
                    explanation="`textContent` renders characters literally without executing HTML/scripts.",
                    prevention="Use `textContent` or an explicit HTML escape helper for untrusted strings.",
                )
            )

    # Check unbalanced braces/parens across non-Python C-style code
    if lang in {"Java", "C", "C++", "C#", "JavaScript", "TypeScript", "Go", "Rust", "PHP", "Kotlin", "Swift", "Dart"}:
        if code.count("{") != code.count("}"):
            issues.append(
                CodeIssue(
                    severity="Critical",
                    description="Unbalanced curly braces `{` and `}`",
                    root_cause=f"Found {code.count('{')} opening `{{` vs {code.count('}')} closing `}}`.",
                    affected_code=lines[0].strip() if lines else "",
                    corrected_code="// Match every opening '{' with a closing '}'",
                    explanation="Mismatched block braces cause compilation/syntax failures.",
                    prevention="Use auto-formatting and editor bracket matching.",
                )
            )

    return issues


def analyze_and_debug_code(
    code: str,
    detection: DetectionResult,
    mode: str = "debug",
) -> str:
    """Inspect user code statically and return structured debug/review findings or line-by-line notes."""
    safe_code = redact_secrets(code)
    lang = detection.language

    if mode == "explain":
        return explain_code_line_by_line(safe_code, lang)

    issues: list[CodeIssue] = []
    if lang == "Python":
        issues.extend(_analyze_python_ast(code))
    issues.extend(_analyze_generic_patterns(code, lang))

    heading = "Code Debugging Report" if mode == "debug" else "Code Review Report"
    if not issues:
        line_count = len(safe_code.splitlines())
        return f"""### {heading} ({lang})

No syntax errors or high-risk static patterns were detected across **{line_count} line(s)** of `{lang}` code.

**Recommended Next Steps:**
- Add unit tests covering edge cases (`None`/empty inputs, boundary values, and error paths).
- Run your language's compiler/linter locally to verify runtime behavior (`python -m py_compile` / `tsc --noEmit` / `eslint`).

> **Note:** Static inspection only — code was not executed."""

    blocks: list[str] = [f"### {heading} ({lang}) — {len(issues)} Issue(s) Found\n"]
    for idx, issue in enumerate(issues, start=1):
        blocks.append(
            f"""#### {idx}. [{issue.severity}] {issue.description}
1. **Root Cause:** {issue.root_cause}
2. **Affected Code:**
```text
{issue.affected_code}
```
3. **Suggested Fix (Before → After):**
```{lang.casefold() if lang != "C++" else "cpp"}
{issue.corrected_code}
```
4. **Explanation:** {issue.explanation}
5. **Prevention Tip:** {issue.prevention}
"""
        )
    blocks.append("> **Note:** Static AST/pattern inspection only — untrusted user code was not executed.")
    return "\n".join(blocks)


def explain_code_line_by_line(code: str, lang: str) -> str:
    """Produce a clear line-by-line static explanation of a code snippet."""
    safe_code = redact_secrets(code)
    lines = safe_code.splitlines()[:60]
    explained: list[str] = [f"### Line-by-Line Code Explanation ({lang})\n"]

    for idx, raw in enumerate(lines, start=1):
        s = raw.strip()
        if not s:
            continue
        if s.startswith(("#", "//", "/*", "*")):
            summary = "Comment explaining intent."
        elif s.startswith(("import ", "from ", "#include", "using ")):
            summary = "Imports external modules, headers, or libraries needed below."
        elif re.match(r"^(?:async\s+)?def\s+|^(?:public|private|protected)?\s*(?:static\s+)?function\s+|^func\s+|^fn\s+", s):
            summary = "Declares a function/method signature and its parameters."
        elif s.startswith(("class ", "struct ", "interface ", "record ")):
            summary = "Defines a class, struct, or data model type."
        elif s.startswith(("if ", "elif ", "else", "switch ")):
            summary = "Branches control flow based on a condition."
        elif s.startswith(("for ", "while ")):
            summary = "Iterates in a loop over items or while a condition holds."
        elif s.startswith(("try", "except", "catch", "finally")):
            summary = "Handles runtime exceptions or cleanup paths."
        elif s.startswith("return "):
            summary = "Returns the computed result back to the caller."
        elif "=" in s and "==" not in s:
            summary = "Evaluates an expression and assigns it to a variable/field."
        else:
            summary = "Executes statement / expression."
        explained.append(f"- **Line {idx}:** `{s}` — {summary}")

    if len(safe_code.splitlines()) > 60:
        explained.append(f"\n*(Truncated explanation after 60 lines; total {len(safe_code.splitlines())} lines.)*")
    explained.append("\n> **Note:** Explained statically without executing the code.")
    return "\n".join(explained)
