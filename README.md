# RED QUEEN

*A self-improving immune system for financial crime.* An adversarial population
invents novel laundering schemes; a deep-learning detector tries to catch them;
every miss becomes the detector's next lesson. Both sides co-evolve — the **Red
Queen dynamic** — and the schemes nobody has seen yet are discovered in a sandbox
instead of in the wild.

> **The promise:** over successive generations, the time-to-detection of a *newly
> invented* scheme falls while the adversary keeps finding fresh evasions —
> producing a characteristic **oscillation** rather than either side "winning."
> A flat line means one side collapsed.

---

## What's here

A full implementation of all ten components in the architecture:

| # | Component | Module |
|---|-----------|--------|
| 1 | Adversary population (personas, mock + Anthropic backends) | `backend/redqueen/adversary` |
| 2 | Scheme Compiler (spec → executable subgraph) | `backend/redqueen/compiler` |
| 3 | Environment (legit background + injection) | `backend/redqueen/environment` |
| 4 | Detector (GraphSAGE Head A + graph-autoencoder Head B) | `backend/redqueen/detector` |
| 5 | Referee (realism / novelty / fitness, reward-hack gate) | `backend/redqueen/referee` |
| 6 | Evolution Controller (selection / mutation / crossover / novelty search) | `backend/redqueen/evolution` |
| 7 | Typology Codex (the value output) | `backend/redqueen/codex` |
| 8 | RAG knowledge layer (FATF / OFAC / EU-AMLD corpus) | `backend/redqueen/rag` |
| 9 | Orchestrator (the generation loop state machine) | `backend/redqueen/orchestrator` |
| 10 | Explainability & reporting | `backend/redqueen/explain` |

The single canonical **feature space** (`backend/redqueen/data/features.py`) is
computed identically on the synthetic working environment and the real **Elliptic**
holdout, so one detector both drives the loop and is anchored against real data
every generation (the anti-overfit guarantee).

---

## Quick start

### Backend

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r backend/requirements.txt

# headless run with a live console
cd backend
python scripts/run.py simulate --generations 20

# (optional) pre-cache the real Elliptic dataset (auto-downloads via PyG)
python scripts/run.py download-elliptic

# serve the API for the dashboard
python scripts/run.py serve         # → http://localhost:8000
```

### Frontend (the dashboard)

```bash
cd frontend
npm install
npm run dev                         # → http://localhost:3000
```

Set `NEXT_PUBLIC_API_BASE` (defaults to `http://localhost:8000`) if the API runs
elsewhere.

### Using the frontier-model adversary

The default adversary is a deterministic, offline mock engine that implements the
exact same `SchemeSpec` contract. To swap in Claude:

```bash
export ANTHROPIC_API_KEY=sk-ant-...
python scripts/run.py simulate --backend anthropic
```

---

## Metrics that prove it's working (§12)

- **Adversary evasion rate** — should *oscillate* (the Red Queen signature).
- **Detector PR-AUC on the frozen real Elliptic holdout** — must not degrade.
- **Time-to-detection** of novel typologies — should fall across generations.
- **Typology-space coverage** — diversity, not just quantity.
- **Realism distribution** — guards against degenerate simulator exploits.

---

## Responsible use

This is **defensive** research. RED QUEEN operates entirely on **synthetic
transaction graphs in a sandbox** and produces **detection signatures**, not
operational instructions. Generated schemes are kept at the **typology / pattern
level** — structure and red-flag signature only, never step-by-step operational
playbooks — and the raw generative prompts are not published. Adversarial ML for
AML is an established field; the boundary above is deliberate and load-bearing.
