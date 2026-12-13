"""Upload the app to a Hugging Face Space (Docker).

Run:  python -m scripts.deploy_hf <hf-username>/<space-name>
Needs HF_TOKEN (a *write* token from https://huggingface.co/settings/tokens) in .env.
API keys are NOT uploaded: add GEMINI_API_KEY, GROQ_API_KEY and TELEGRAM_BOT_TOKEN as
Secrets in the Space's Settings page.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from huggingface_hub import HfApi  # noqa: E402

from src.config import ROOT, secret  # noqa: E402

SPACE_README = """---
title: AI Maintenance Engineer
emoji: 🛠️
colorFrom: yellow
colorTo: red
sdk: docker
app_port: 7860
pinned: false
short_description: Predict failures, guide technicians in Urdu, auto work orders
---

# AI Maintenance Engineer for Pakistani Factories (Infinity Hack '26)

Source code and documentation: https://github.com/Rajafarhan69/ai-maintenance-engineer
"""

IGNORE = [".venv/*", ".env", "data/*", "state/*", ".claude/*", "**/__pycache__/*", "*.pyc",
          ".git/*", "README.md", ".pytest_cache/*"]


def main(space_id: str):
    token = secret("HF_TOKEN")
    if not token:
        sys.exit("Put a write token in .env as HF_TOKEN first.")
    api = HfApi(token=token)
    api.create_repo(space_id, repo_type="space", space_sdk="docker", exist_ok=True)
    api.upload_folder(folder_path=str(ROOT), repo_id=space_id, repo_type="space",
                      ignore_patterns=IGNORE, commit_message="Deploy app")
    api.upload_file(path_or_fileobj=SPACE_README.encode("utf-8"), path_in_repo="README.md",
                    repo_id=space_id, repo_type="space", commit_message="Space card")
    print(f"Uploaded. Live at https://huggingface.co/spaces/{space_id}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "")
