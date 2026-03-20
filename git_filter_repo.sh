#!/usr/bin/env bash

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

log() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

error() {
    echo -e "${RED}[ERROR]${NC} $1"
    exit 1
}

# 1. Check if we are in a git repository
if [ ! -d ".git" ]; then
    error "Not a git repository root. Please run this from the root of the repository."
fi

# 2. Confirmation Prompt
echo "---------------------------------------------------------"
warn "This script will PERMANENTLY remove .env files from git history."
warn "It will rewritten history and FORCE PUSH to origin."
warn "This is a DESTRUCTIVE operation."
echo "---------------------------------------------------------"
read -p "Are you sure you want to proceed? (y/N) " -n 1 -r
echo
if [[ ! $REPLY =~ ^[Yy]$ ]]; then
    log "Operation cancelled."
    exit 1
fi

# 3. Ensure git-filter-repo is installed
if ! command -v git-filter-repo &> /dev/null; then
    log "git-filter-repo not found. Attempting to install..."
    if command -v pip &> /dev/null; then
        pip install git-filter-repo
    elif command -v pip3 &> /dev/null; then
        pip3 install git-filter-repo
    else
        error "pip not found. Please install git-filter-repo manually."
    fi
fi

# 4. Backup branch & Remote
log "Creating backup branch 'backup-before-env-cleanup'..."
git branch -f backup-before-env-cleanup HEAD || true

# Capture current remote (git-filter-repo removes it)
CURRENT_REMOTE=$(git remote get-url origin 2>/dev/null || echo "")
if [ -z "$CURRENT_REMOTE" ]; then
    warn "No remote 'origin' found."
    read -p "Enter git remote URL (default: https://github.com/kishorekavery/doc_ai.git): " USER_REMOTE
    CURRENT_REMOTE=${USER_REMOTE:-"https://github.com/kishorekavery/doc_ai.git"}
fi
log "Will restore remote as: $CURRENT_REMOTE"

# 5. Stop tracking .env files
log "Updating .gitignore..."
if ! grep -q ".env" .gitignore 2>/dev/null; then
    echo ".env" >> .gitignore
fi
if ! grep -q ".env.*" .gitignore 2>/dev/null; then
    echo ".env.*" >> .gitignore
fi

git add .gitignore
git commit -m "chore: add .env to gitignore" || true

# 6. Remove .env from history (Recursive)
log "Rewriting git history to remove .env files recursively..."
# --path-glob matches patterns
git filter-repo \
    --path .env \
    --path .env.prod \
    --path .env.dev \
    --path-glob '*/.env' \
    --path-glob '*/.env.*' \
    --invert-paths \
    --force

# 7. Restore Remote
log "Restoring remote 'origin'..."
git remote add origin "$CURRENT_REMOTE" || git remote set-url origin "$CURRENT_REMOTE"

# 8. Reflog Expire & GC (Crucial for removing cached objects)
log "Expiring reflog and running garbage collection..."
git reflog expire --expire=now --all
git gc --prune=now --aggressive

# 9. Force Push
log "Force pushing changes to origin..."
read -p "Ready to force push to origin? (y/N) " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    git push origin --force --all
    git push origin --force --tags
    log "Cleanup complete! Repository history rewritten."
    warn "Team members must re-clone the repository."
    
    # 10. Prevent Next Time (Global Config)
    log "Configuring global gitignore..."
    git config --global core.excludesfile ~/.gitignore_global
    echo ".env" >> ~/.gitignore_global
    log "Added .env to ~/.gitignore_global"
    
    echo "---------------------------------------------------------"
    echo "IMPORTANT: Go to GitHub -> Settings -> Security -> Secret scanning -> Request removal"
    echo "Repo URL: $CURRENT_REMOTE"
    echo "---------------------------------------------------------"
else
    log "Skipped push. You can push manually when ready."
fi
