#!/usr/bin/env bash
set -euo pipefail

SKILL_NAME="space-card"
REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MODE="link"

for arg in "$@"; do
  case "$arg" in
    --copy) MODE="copy" ;;
    --link) MODE="link" ;;
    --uninstall) MODE="uninstall" ;;
    -h|--help)
      echo "Usage: ./install.sh [--link | --copy | --uninstall]"
      exit 0
      ;;
  esac
done

HOST_DIRS=(
  "${HOME}/.agents/skills"
  "${HOME}/.codex/skills"
  "${HOME}/.workbuddy/skills"
  "${HOME}/.claude/skills"
)

install_target() {
  local parent_dir="$1"
  local target_dir="${parent_dir}/${SKILL_NAME}"

  mkdir -p "${parent_dir}"

  if [[ "${MODE}" == "uninstall" ]]; then
    if [[ -L "${target_dir}" || -d "${target_dir}" ]]; then
      rm -rf "${target_dir}"
      echo "[REMOVED] ${target_dir}"
    fi
    return
  fi

  if [[ -L "${target_dir}" ]]; then
    rm -f "${target_dir}"
  elif [[ -d "${target_dir}" ]]; then
    rm -rf "${target_dir}"
  fi

  if [[ "${MODE}" == "copy" ]]; then
    mkdir -p "${target_dir}"
    cp -R "${REPO_DIR}/SKILL.md" "${REPO_DIR}/scripts" "${REPO_DIR}/references" "${REPO_DIR}/examples" "${REPO_DIR}/config.example.json" "${REPO_DIR}/requirements.txt" "${target_dir}/"
    echo "[COPIED]  ${target_dir}"
  else
    ln -s "${REPO_DIR}" "${target_dir}"
    echo "[LINKED]  ${target_dir} -> ${REPO_DIR}"
  fi
}

echo "=== SPACE CARD Skill Installer (${MODE}) ==="
for dir in "${HOST_DIRS[@]}"; do
  install_target "${dir}"
done
echo "=== Done. Skill '${SKILL_NAME}' is ready across Gemini/Antigravity, Codex/GPT, WorkBuddy, and Claude Code. ==="
