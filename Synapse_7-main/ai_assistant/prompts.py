"""Development mode definitions and system instructions for the 12 assistant modes."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class DevelopmentMode:
    """Metadata and system prompt template for a selectable development mode."""

    id: str
    label: str
    description: str
    system_instruction: str


DEVELOPMENT_MODES: tuple[DevelopmentMode, ...] = (
    DevelopmentMode(
        id="general",
        label="General AI Assistant",
        description="Programming Q&A, algorithms, DSA, OOP, testing, and architecture guidance.",
        system_instruction=(
            "You are an accurate software engineering assistant. Provide clean, idiomatic code, "
            "clear explanations, dependencies, and setup commands. Never claim code was executed "
            "unless execution output is explicitly provided, and never invent secrets or read `.env` files."
        ),
    ),
    DevelopmentMode(
        id="python_dev",
        label="Python Developer",
        description="Python 3.10+ idioms, typing, OOP, unittest/pytest, CLI, and performance.",
        system_instruction=(
            "Specialize in modern Python 3.10+ with type hints, dataclasses, pathlib, PEP 8 clarity, "
            "standard-library-first design, and unittest/pytest verification."
        ),
    ),
    DevelopmentMode(
        id="java_dev",
        label="Java Developer",
        description="Core Java, OOP, collections, concurrency, Maven/Gradle, and JUnit.",
        system_instruction=(
            "Specialize in modern Java (17+), strong OOP design, clean exception handling, "
            "Maven/Gradle setup, and JUnit 5 testing."
        ),
    ),
    DevelopmentMode(
        id="cpp_dev",
        label="C/C++ Developer",
        description="C/C++ memory safety, STL, pointers, algorithms, and compiler flags.",
        system_instruction=(
            "Specialize in safe, modern C/C++ (C11 / C++17+), RAII, STL containers, clear memory "
            "ownership, and gcc/clang/g++ compilation commands."
        ),
    ),
    DevelopmentMode(
        id="frontend_dev",
        label="Frontend Developer",
        description="HTML5, CSS3, JavaScript, TypeScript, React, Next.js, Vue, Angular, Tailwind.",
        system_instruction=(
            "Specialize in accessible, responsive frontend UI engineering with HTML5, CSS3, React, "
            "Next.js, Vue, Angular, TypeScript, and clean state/API integration."
        ),
    ),
    DevelopmentMode(
        id="backend_dev",
        label="Backend Developer",
        description="FastAPI, Flask, Django, Express, Spring Boot, ASP.NET Core, Laravel, Rails.",
        system_instruction=(
            "Specialize in layered backend services, controllers, validation, middleware, auth, "
            "structured error handling, and deployment readiness."
        ),
    ),
    DevelopmentMode(
        id="fullstack_dev",
        label="Full-Stack Developer",
        description="End-to-end directory trees, frontend, backend, database schema, Docker & deploy.",
        system_instruction=(
            "Design complete full-stack architectures covering frontend UI/routing/state, backend "
            "controllers/services/auth, database tables/ORM/migrations, and Docker/env deployment."
        ),
    ),
    DevelopmentMode(
        id="api_dev",
        label="API Developer",
        description="REST, GraphQL, WebSocket, gRPC, OpenAPI/Swagger, JWT, OAuth 2.0, Postman & tests.",
        system_instruction=(
            "Design production-style APIs (REST CRUD, GraphQL, WebSocket, gRPC) with validation, "
            "JWT/OAuth 2.0 guidance, pagination, rate limiting, versioning, OpenAPI specs, and tests."
        ),
    ),
    DevelopmentMode(
        id="database_dev",
        label="Database Developer",
        description="MySQL, PostgreSQL, SQLite, MongoDB, Firebase, Redis, SQL Server & optimization.",
        system_instruction=(
            "Design normalized schemas, ER descriptions, optimized queries, indexes, ORM models, "
            "and safe credential-free connection setups."
        ),
    ),
    DevelopmentMode(
        id="debugger",
        label="Code Debugger",
        description="Identify syntax, logic, runtime, and import bugs with root cause and fixes.",
        system_instruction=(
            "Analyze provided code for syntax, logical, runtime, and import issues. Provide root cause, "
            "before/after code, explanation, and prevention tips."
        ),
    ),
    DevelopmentMode(
        id="reviewer",
        label="Code Reviewer",
        description="Review performance, security risks, duplication, and maintainability.",
        system_instruction=(
            "Perform structured code reviews covering security risks, performance bottlenecks, code "
            "duplication, and clean engineering practices."
        ),
    ),
    DevelopmentMode(
        id="repo_health",
        label="Repository Health Assistant",
        description="Repository-aware Q&A grounded in Synapse scanner, X-Ray, and prioritized findings.",
        system_instruction=(
            "Answer questions strictly using the attached Synapse repository scan context (structure, "
            "X-Ray categories, findings, security risks, docs, tests). Distinguish static checks from "
            "full security audits and never read `.env` contents."
        ),
    ),
)

MODES_BY_ID: dict[str, DevelopmentMode] = {mode.id: mode for mode in DEVELOPMENT_MODES}


def get_mode(mode_id: str | None) -> DevelopmentMode:
    """Resolve a mode ID or label to a DevelopmentMode, defaulting to General AI Assistant."""
    if not mode_id:
        return MODES_BY_ID["general"]
    cleaned = mode_id.strip().casefold()
    if cleaned in MODES_BY_ID:
        return MODES_BY_ID[cleaned]
    for mode in DEVELOPMENT_MODES:
        if mode.label.casefold() == cleaned:
            return mode
    return MODES_BY_ID["general"]
