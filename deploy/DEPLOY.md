# Deploying RED QUEEN

## GitHub
The repo is a normal git project. Commits are authored as the repo owner (no
assistant co-author trailer).

```bash
gh repo create red-queen --public --source=. --remote=origin --push
# or, with an existing empty repo:
git remote add origin https://github.com/<you>/red-queen.git
git push -u origin main
```

## Hugging Face — Docker Space (one image, one port)
The `Dockerfile` builds the Next.js frontend as a static export and runs FastAPI
(which serves both `/api` + the WebSocket and the static frontend) on port 7860.

1. Create a **Docker** Space at https://huggingface.co/new-space (SDK = Docker).
2. The Space's root `README.md` must carry the HF config frontmatter — use
   [`deploy/hf-README.md`](hf-README.md) as that file.
3. Push the project to the Space's git remote:

```bash
pip install -U "huggingface_hub[cli]"
huggingface-cli login                       # paste an HF token (write scope)

# from the project root:
huggingface-cli repo create red-queen --type space --space_sdk docker -y
git remote add space https://huggingface.co/spaces/<you>/red-queen
cp deploy/hf-README.md README_HF.md         # the push step swaps this in as README.md
git push space main
```

The build takes several minutes (CPU torch + PyG). The free CPU tier (2 vCPU /
16 GB) runs the loop fine, just slower than local Apple-silicon; the first
holdout eval downloads Elliptic at runtime.

### Notes
- No secrets are committed. The adversary/referee default to the deterministic
  mock; set `ANTHROPIC_API_KEY` as a Space **secret** only if you want the Claude
  engine.
- A small pre-baked showcase run ships in the image so the dashboard has data on
  first load.
