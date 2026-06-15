"""RED QUEEN API server.

Exposes the co-evolutionary loop to the dashboard: create/start runs, stream the
generation loop live over a WebSocket, and read run state, the Typology Codex,
personas and the grounding corpus. The loop itself is synchronous torch/CPU work,
so each run executes in a background thread; events are bridged into asyncio and
fanned out to all subscribed WebSocket clients.
"""
from __future__ import annotations

import asyncio
import json
import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from redqueen.config import Config, RUN_DIR
from redqueen.adversary.personas import PERSONAS
from redqueen.rag.corpus import TYPOLOGY_CORPUS
from redqueen.orchestrator.loop import RedQueenLoop


app = FastAPI(title="RED QUEEN", version="1.0")
app.add_middleware(
    CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"],
)


# --------------------------------------------------------------------------- #
#  Run manager
# --------------------------------------------------------------------------- #
class RunHandle:
    def __init__(self, loop: RedQueenLoop, generations: int):
        self.loop = loop
        self.generations = generations
        self.thread: threading.Thread | None = None
        self.subscribers: list[asyncio.Queue] = []
        self.event_log: list[dict] = []
        self.status = "created"
        self.stop_flag = threading.Event()
        self.aioloop: asyncio.AbstractEventLoop | None = None

    def broadcast(self, evt: dict):
        self.event_log.append(evt)
        if len(self.event_log) > 5000:
            self.event_log = self.event_log[-3000:]
        if self.aioloop is None:
            return
        for q in list(self.subscribers):
            try:
                self.aioloop.call_soon_threadsafe(q.put_nowait, evt)
            except Exception:
                pass


class RunManager:
    def __init__(self):
        self.runs: dict[str, RunHandle] = {}

    def create(self, cfg: Config, generations: int) -> RunHandle:
        loop = RedQueenLoop(cfg, emit=lambda e: None)
        handle = RunHandle(loop, generations)
        loop.emit_cb = handle.broadcast
        self.runs[loop.run_id] = handle
        return handle

    def start(self, handle: RunHandle, aioloop: asyncio.AbstractEventLoop):
        handle.aioloop = aioloop
        handle.status = "running"

        def _worker():
            try:
                handle.loop.bootstrap()
                for _ in range(handle.generations):
                    if handle.stop_flag.is_set():
                        break
                    handle.loop.run_generation()
                handle.status = "stopped" if handle.stop_flag.is_set() else "done"
            except Exception as ex:
                handle.status = "error"
                handle.broadcast({"type": "error", "error": str(ex)})
            finally:
                handle.broadcast({"type": "run_finished", "status": handle.status})

        handle.thread = threading.Thread(target=_worker, daemon=True)
        handle.thread.start()


MANAGER = RunManager()


# --------------------------------------------------------------------------- #
#  Schemas
# --------------------------------------------------------------------------- #
class CreateRunRequest(BaseModel):
    generations: int = 20
    background_nodes: int = 4000
    population_size: int = 8
    schemes_per_generation: int = 8
    adversary_backend: str = "mock"      # "mock" | "anthropic"
    seed: int = 1337
    holdout_eval_every: int = 2
    head_a_epochs: int = 40
    finetune_epochs: int = 12


# --------------------------------------------------------------------------- #
#  Endpoints
# --------------------------------------------------------------------------- #
@app.get("/api/health")
def health():
    return {"status": "ok", "active_runs": len(MANAGER.runs)}


@app.get("/api/personas")
def personas():
    return [{
        "name": p.name, "family": p.family.value, "blurb": p.blurb,
        "tactics": [t.value for t in p.favoured_tactics],
        "entities": [e.value for e in p.favoured_entities],
    } for p in PERSONAS]


@app.get("/api/typologies")
def typologies():
    return TYPOLOGY_CORPUS


@app.get("/api/config")
def default_config():
    return Config().to_dict()


@app.post("/api/runs")
async def create_run(req: CreateRunRequest):
    cfg = Config()
    cfg.loop.generations = req.generations
    cfg.loop.background_nodes = req.background_nodes
    cfg.loop.schemes_per_generation = req.schemes_per_generation
    cfg.loop.holdout_eval_every = req.holdout_eval_every
    cfg.loop.seed = req.seed
    cfg.adversary.population_size = req.population_size
    cfg.adversary.backend = req.adversary_backend
    cfg.referee.backend = req.adversary_backend
    cfg.detector.head_a_epochs = req.head_a_epochs
    cfg.detector.finetune_epochs = req.finetune_epochs
    handle = MANAGER.create(cfg, req.generations)
    MANAGER.start(handle, asyncio.get_running_loop())
    return {"run_id": handle.loop.run_id, "status": handle.status}


@app.post("/api/runs/{run_id}/stop")
def stop_run(run_id: str):
    h = MANAGER.runs.get(run_id)
    if not h:
        raise HTTPException(404, "run not found")
    h.stop_flag.set()
    return {"run_id": run_id, "status": "stopping"}


@app.get("/api/runs")
def list_runs():
    live = {rid: {"status": h.status, "generation": h.loop.generation}
            for rid, h in MANAGER.runs.items()}
    persisted = []
    for d in sorted(RUN_DIR.glob("run_*"), reverse=True):
        sf = d / "state.json"
        if sf.exists():
            try:
                st = json.loads(sf.read_text())
                persisted.append({
                    "run_id": st["run_id"], "generation": st["generation"],
                    "codex_size": st.get("codex_summary", {}).get("n_entries", 0),
                    "oscillation": st.get("oscillation", {}).get("verdict", ""),
                    "live": st["run_id"] in live,
                    "status": live.get(st["run_id"], {}).get("status", "saved"),
                })
            except Exception:
                pass
    return {"runs": persisted, "live": live}


def _load_state(run_id: str) -> dict:
    h = MANAGER.runs.get(run_id)
    if h:
        return {**h.loop.snapshot(), "status": h.status,
                "scheme_records": [r.__dict__ for r in h.loop.scheme_records[-400:]],
                "background": h.loop.background.stats()}
    sf = RUN_DIR / run_id / "state.json"
    if sf.exists():
        return json.loads(sf.read_text())
    raise HTTPException(404, "run not found")


@app.get("/api/runs/{run_id}/state")
def run_state(run_id: str):
    return _load_state(run_id)


@app.get("/api/runs/{run_id}/codex")
def run_codex(run_id: str):
    h = MANAGER.runs.get(run_id)
    if h:
        return {"entries": [e.model_dump() for e in h.loop.codex.entries]}
    cf = RUN_DIR / run_id / "codex.jsonl"
    if cf.exists():
        entries = [json.loads(l) for l in cf.read_text().splitlines() if l.strip()]
        return {"entries": entries}
    raise HTTPException(404, "codex not found")


@app.get("/api/runs/{run_id}/codex/{entry_id}")
def codex_entry(run_id: str, entry_id: str):
    data = run_codex(run_id)
    for e in data["entries"]:
        if e.get("entry_id") == entry_id or e.get("entry_id") == f"#{entry_id}":
            return e
    raise HTTPException(404, "entry not found")


@app.websocket("/api/runs/{run_id}/stream")
async def stream(ws: WebSocket, run_id: str):
    await ws.accept()
    h = MANAGER.runs.get(run_id)
    if not h:
        await ws.send_json({"type": "error", "error": "run not found"})
        await ws.close()
        return
    q: asyncio.Queue = asyncio.Queue()
    # replay history so a late subscriber catches up
    for evt in h.event_log[-200:]:
        await ws.send_json(evt)
    h.subscribers.append(q)
    try:
        while True:
            evt = await q.get()
            await ws.send_json(evt)
    except WebSocketDisconnect:
        pass
    finally:
        if q in h.subscribers:
            h.subscribers.remove(q)


# --------------------------------------------------------------------------- #
#  Static frontend (Hugging Face Space single-port deploy)
#  If a built Next.js export is present, serve it at "/" — mounted LAST so the
#  /api routes and the WebSocket keep priority. Harmless/absent in local dev.
# --------------------------------------------------------------------------- #
import os
from fastapi.staticfiles import StaticFiles

_FRONTEND_DIST = os.environ.get(
    "FRONTEND_DIST", str(Path(__file__).resolve().parents[2] / "frontend" / "out")
)
if Path(_FRONTEND_DIST).is_dir():
    app.mount("/", StaticFiles(directory=_FRONTEND_DIST, html=True), name="frontend")


if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", 7860))
    uvicorn.run(app, host="0.0.0.0", port=port)
