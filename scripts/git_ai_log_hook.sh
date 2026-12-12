#!/usr/bin/env bash
# Shared git hook body: sweep Antigravity/Gemini prompts, then submit AI logs.
# Called from post-commit (PyCharm Commit) and pre-push. Never blocks git.
bash scripts/_pyrun.sh scripts/log_antigravity.py --auto || true
bash scripts/_pyrun.sh scripts/submit_log.py || true
exit 0
