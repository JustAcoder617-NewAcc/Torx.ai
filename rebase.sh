#!/usr/bin/env bash set -Eeuo pipefail

REPO_URL="https://github.com/JustAcoder617-NewAcc/Torx.ai.git" EXPECTED_REPO="JustAcoder617-NewAcc/Torx.ai"

echo "======================================" echo " TORX.AI GIT SYNC" echo "======================================"

Verify Git repository

if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then echo "ERROR: Execute este script dentro do repositorio Torx.ai." exit 1 fi

ROOT="$(git rev-parse --show-toplevel)" cd "$ROOT"

Verify remote

REMOTE_URL="$(git remote get-url origin)"

if [[ "REMOTEURL"!=∗"EXPECTED_REPO"* ]]; then echo "ERROR: Este nao parece ser o repositorio esperado." echo "Remote: $REMOTE_URL" exit 1 fi

Verify clean working tree

if [[ -n "$(git status --porcelain)" ]]; then echo "ERROR: Existem alteracoes locais nao commitadas." echo "Faca commit ou stash antes de continuar." git status --short exit 1 fi

CURRENT_BRANCH="$(git branch --show-current)"

if [[ -z "$CURRENT_BRANCH" ]]; then echo "ERROR: HEAD detached." exit 1 fi

echo "[1/5] Fetching origin..." git fetch origin

echo "[2/5] Updating current branch with rebase..." git pull --rebase origin "$CURRENT_BRANCH"

echo "[3/5] Configuring sparse checkout..."

Preserve existing sparse-checkout directories when possible

if git config --bool core.sparseCheckout | grep -q true; then mapfile -t DIRS < <(git sparse-checkout list) else DIRS=() fi

If no previous configuration exists, include normal project folders

if [[ ${#DIRS[@]} -eq 0 ]]; then DIRS=( Torx_Chat Torx_Coder Torx_Configs TorxApp tests .github ) fi

Apply sparse checkout, excluding CTO/

git sparse-checkout set "${DIRS[@]}"

echo "[4/5] Reapplying sparse checkout..." git sparse-checkout reapply

echo "[5/5] Verifying..." if [[ -d "CTO" ]]; then echo "WARNING: CTO directory is still present." else echo "SUCCESS: CTO directory is absent from working tree." fi

echo "" echo "======================================" echo " TORX.AI SYNC COMPLETED" echo "======================================" echo "Branch: $CURRENT_BRANCH" echo "Sparse checkout:" git sparse-checkout list echo "" git status --short
