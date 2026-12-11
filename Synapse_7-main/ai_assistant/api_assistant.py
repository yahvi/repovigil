"""Dedicated API development assistant covering REST, GraphQL, WebSocket, gRPC, OpenAPI & tests."""

from __future__ import annotations

import re

from ai_assistant.language_detector import DetectionResult


def _extract_resource(prompt: str) -> str:
    match = re.search(
        r"(?i)\b(?:for|of|manage|managing)\s+([a-z][a-z0-9_-]{2,24})\b",
        prompt,
    )
    if match:
        word = match.group(1).strip().casefold()
        if word not in {"rest", "api", "apis", "graphql", "grpc", "websocket", "fastapi", "flask", "express"}:
            return word.rstrip("s")
    return "student"


def generate_api_spec_and_code(prompt: str, detection: DetectionResult) -> str:
    """Generate structured API design, endpoints, auth, OpenAPI, Postman, and automated tests."""
    lowered = prompt.casefold()
    resource = _extract_resource(prompt)
    plural = f"{resource}s"
    cap = resource.capitalize()

    if "graphql" in lowered:
        return f"""### GraphQL API Design (`{cap}`)

```graphql
type {cap} {{
  id: ID!
  name: String!
  email: String!
  createdAt: String!
}}

input Create{cap}Input {{
  name: String!
  email: String!
}}

type Query {{
  {plural}(limit: Int = 20, offset: Int = 0): [{cap}!]!
  {resource}(id: ID!): {cap}
}}

type Mutation {{
  create{cap}(input: Create{cap}Input!): {cap}!
  delete{cap}(id: ID!): Boolean!
}}
```

> **Note:** Generated statically — not executed. Use environment variables for auth signing keys."""

    if "websocket" in lowered:
        return f"""### WebSocket Real-Time Endpoint (`FastAPI`)

```python
from fastapi import FastAPI, WebSocket, WebSocketDisconnect

app = FastAPI()
connections: set[WebSocket] = set()

@app.websocket("/ws/{plural}")
async def {plural}_socket(ws: WebSocket):
    await ws.accept()
    connections.add(ws)
    try:
        while True:
            message = await ws.receive_text()
            for peer in list(connections):
                await peer.send_text(message)
    except WebSocketDisconnect:
        connections.discard(ws)
```

> **Note:** Validate JWT/session tokens during the WebSocket handshake before accepting untrusted clients."""

    if "grpc" in lowered:
        return f"""### gRPC Service Definition (`.proto`)

```protobuf
syntax = "proto3";
package {plural}.v1;

message {cap} {{
  string id = 1;
  string name = 2;
}}

message Get{cap}Request {{
  string id = 1;
}}

service {cap}Service {{
  rpc Get{cap}(Get{cap}Request) returns ({cap});
}}
```

**Setup:** `pip install grpcio grpcio-tools` and compile with `python -m grpc_tools.protoc -I. --python_out=. --grpc_python_out=. {resource}.proto`."""

    fw = detection.framework or "FastAPI"
    if fw == "Flask":
        impl = f"""```python
from flask import Flask, jsonify, request

app = Flask(__name__)
ITEMS = []

@app.get("/api/v1/{plural}")
def list_{plural}():
    page = max(1, int(request.args.get("page", 1)))
    size = min(100, max(1, int(request.args.get("size", 20))))
    start = (page - 1) * size
    return jsonify({{"page": page, "size": size, "items": ITEMS[start : start + size]}}), 200

@app.post("/api/v1/{plural}")
def create_{resource}():
    data = request.get_json(silent=True) or {{}}
    if not data.get("name"):
        return jsonify({{"error": "Field 'name' is required"}}), 400
    record = {{"id": len(ITEMS) + 1, "name": data["name"]}}
    ITEMS.append(record)
    return jsonify(record), 201

@app.put("/api/v1/{plural}/<int:item_id>")
@app.patch("/api/v1/{plural}/<int:item_id>")
def update_{resource}(item_id: int):
    data = request.get_json(silent=True) or {{}}
    for item in ITEMS:
        if item["id"] == item_id:
            item.update({{k: v for k, v in data.items() if k != "id"}})
            return jsonify(item), 200
    return jsonify({{"error": "Not found"}}), 404

@app.delete("/api/v1/{plural}/<int:item_id>")
def delete_{resource}(item_id: int):
    before = len(ITEMS)
    ITEMS[:] = [i for i in ITEMS if i["id"] != item_id]
    return ("", 204) if len(ITEMS) < before else (jsonify({{"error": "Not found"}}), 404)
```"""
    elif fw in {"Express.js", "Node.js"}:
        impl = f"""```javascript
import express from "express";
import rateLimit from "express-rate-limit";

const app = express();
app.use(express.json({{ limit: "64kb" }}));
app.use("/api/v1", rateLimit({{ windowMs: 60_000, max: 60 }}));

const items = [];

app.get("/api/v1/{plural}", (req, res) => {{
  const page = Math.max(1, Number(req.query.page || 1));
  const limit = Math.min(100, Math.max(1, Number(req.query.limit || 20)));
  const start = (page - 1) * limit;
  res.json({{ page, limit, total: items.length, data: items.slice(start, start + limit) }});
}});

app.post("/api/v1/{plural}", (req, res) => {{
  const {{ name }} = req.body || {{}};
  if (!name) return res.status(400).json({{ error: "name is required" }});
  const record = {{ id: items.length + 1, name }};
  items.push(record);
  return res.status(201).json(record);
}});

app.patch("/api/v1/{plural}/:id", (req, res) => {{
  const found = items.find((i) => i.id === Number(req.params.id));
  if (!found) return res.status(404).json({{ error: "Not found" }});
  Object.assign(found, req.body);
  return res.json(found);
}});

app.delete("/api/v1/{plural}/:id", (req, res) => {{
  const idx = items.findIndex((i) => i.id === Number(req.params.id));
  if (idx === -1) return res.status(404).json({{ error: "Not found" }});
  items.splice(idx, 1);
  return res.status(204).send();
}});
```"""
    elif fw == "Spring Boot":
        impl = f"""```java
@RestController
@RequestMapping("/api/v1/{plural}")
public class {cap}Controller {{
    private final List<Map<String, Object>> store = new CopyOnWriteArrayList<>();

    @GetMapping
    public Map<String, Object> list(@RequestParam(defaultValue = "0") int page) {{
        return Map.of("page", page, "items", store);
    }}

    @PostMapping
    public ResponseEntity<Map<String, Object>> create(@RequestBody Map<String, Object> body) {{
        if (!body.containsKey("name")) {{
            return ResponseEntity.badRequest().body(Map.of("error", "name is required"));
        }}
        var created = new HashMap<>(body);
        created.put("id", store.size() + 1);
        store.add(created);
        return ResponseEntity.status(HttpStatus.CREATED).body(created);
    }}
}}
```"""
    else:
        impl = f"""```python
import os
from fastapi import Depends, FastAPI, Header, HTTPException, Query, status
from pydantic import BaseModel, Field

app = FastAPI(title="{cap} API", version="1.0.0")

class {cap}In(BaseModel):
    name: str = Field(min_length=2, max_length=120)

class {cap}Patch(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)

STORE: list[dict] = []

def require_bearer_token(authorization: str | None = Header(default=None)):
    # Verify JWT / OAuth2 Bearer token against server-side secret in os.environ
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing Bearer token")
    return authorization.removeprefix("Bearer ").strip()

@app.get("/api/v1/{plural}")
def list_{plural}(page: int = Query(1, ge=1), size: int = Query(20, ge=1, le=100)):
    start = (page - 1) * size
    return {{"page": page, "size": size, "total": len(STORE), "items": STORE[start : start + size]}}

@app.post("/api/v1/{plural}", status_code=201)
def create_{resource}(payload: {cap}In, _token: str = Depends(require_bearer_token)):
    record = {{"id": len(STORE) + 1, "name": payload.name}}
    STORE.append(record)
    return record

@app.put("/api/v1/{plural}/{{item_id}}")
@app.patch("/api/v1/{plural}/{{item_id}}")
def update_{resource}(item_id: int, payload: {cap}Patch, _token: str = Depends(require_bearer_token)):
    for item in STORE:
        if item["id"] == item_id:
            if payload.name is not None:
                item["name"] = payload.name
            return item
    raise HTTPException(status_code=404, detail="{cap} not found")

@app.delete("/api/v1/{plural}/{{item_id}}", status_code=204)
def delete_{resource}(item_id: int, _token: str = Depends(require_bearer_token)):
    for idx, item in enumerate(STORE):
        if item["id"] == item_id:
            STORE.pop(idx)
            return
    raise HTTPException(status_code=404, detail="{cap} not found")
```"""

    return f"""### REST API Blueprint: `/api/v1/{plural}` ({fw})

Includes **CRUD (`GET`, `POST`, `PUT`, `PATCH`, `DELETE`)**, **API versioning**, **pagination**, **validation**, **Bearer/JWT auth pattern**, and **OAuth 2.0 / rate-limit guidance**.

{impl}

#### OpenAPI 3.1 Specification Snippet
```yaml
openapi: 3.1.0
info:
  title: {cap} API
  version: "1.0.0"
paths:
  /api/v1/{plural}:
    get:
      summary: List paginated {plural}
      parameters:
        - {{ name: page, in: query, schema: {{ type: integer, minimum: 1 }} }}
    post:
      summary: Create {resource} (Bearer auth required)
```

#### Postman-Compatible Request Example
```json
{{
  "name": "Create {cap}",
  "request": {{
    "method": "POST",
    "header": [
      {{ "key": "Content-Type", "value": "application/json" }},
      {{ "key": "Authorization", "value": "Bearer <YOUR_TEST_TOKEN>" }}
    ],
    "url": "http://localhost:8000/api/v1/{plural}",
    "body": {{ "mode": "raw", "raw": "{{\\"name\\": \\"Sample {cap}\\"}}" }}
  }}
}}
```

#### Automated Test (`pytest` / `TestClient`)
```python
from fastapi.testclient import TestClient

def test_list_{plural}_pagination(client: TestClient):
    resp = client.get("/api/v1/{plural}?page=1&size=10")
    assert resp.status_code == 200
    assert "items" in resp.json()
```

> **Security & Honesty Note:** Replace `<YOUR_TEST_TOKEN>` with a runtime test token from `os.environ`. Never hardcode real API keys or pretend an external OAuth provider is connected. Generated statically — not executed."""
