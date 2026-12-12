#!/usr/bin/env bash
# Install git hooks that submit AI logs (POSIX / Git Bash).
# Run once after cloning: bash scripts/setup_hooks.sh
# post-commit: fires on PyCharm / git commit
# pre-push:    fires on git push (safety net if commit hooks were skipped)
set -e

install_hook() {
  local name="$1"
  local file=".git/hooks/$name"
  cat > "$file" <<'EOF'
#!/usr/bin/env bash
# Submit AI logs. Never block git.
bash scripts/git_ai_log_hook.sh || true
exit 0
EOF
  chmod +x "$file"
  echo "[ai-log] Git $name hook installed."
}

install_hook post-commit
install_hook pre-push

chmod +x scripts/_pyrun.sh scripts/git_ai_log_hook.sh 2>/dev/null || true

mkdir -p .ai-log
touch .ai-log/.gitkeep

echo "[ai-log] Setup complete. Commit and push both submit logs. Configure AI_LOG_SERVER in your .env file."
