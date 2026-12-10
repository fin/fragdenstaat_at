#!/bin/bash
set -e

# macOS's System Integrity Protection purges the environment variables controlling
# `dyld` when launching protected processes (https://developer.apple.com/library/archive/documentation/Security/Conceptual/System_Integrity_Protection_Guide/RuntimeProtections/RuntimeProtections.html#//apple_ref/doc/uid/TP40016462-CH3-SW1)
# This causes macOS to remove the DYLD_ env variables when running this script, so we have to set them again
if [ !  -z "${FRAGDENSTAAT_DYLD_LIBRARY_PATH:-}" ]; then
  export LD_LIBRARY_PATH=${FRAGDENSTAAT_DYLD_LIBRARY_PATH:-}:${LD_LIBRARY_PATH:-}
  export DYLD_LIBRARY_PATH=$LD_LIBRARY_PATH:${DYLD_LIBRARY_PATH:-}
fi

MAIN=fragdenstaat_at
# REPOS=("froide" "froide-campaign" "froide-legalaction" "froide-food" "froide-payment" "froide-crowdfunding" "froide-govplan" "froide-fax" "froide-exam" "django-filingcabinet")
REPOS=("froide" "froide-payment" "froide-fax" "django-filingcabinet" )
# FRONTEND_DIR=("froide" "froide_food" "froide_exam" "froide_campaign" "froide_payment" "froide_legalaction" "filingcabinet")
FRONTEND_DIR=("froide" "froide-payment" "django-filingcabinet")
# FRONTEND=("froide" "froide_food" "froide_exam" "froide_campaign" "froide_payment" "froide_legalaction" "@okfde/filingcabinet")
FRONTEND=("froide" "froide_payment" "@okfde/filingcabinet")
FRONTEND_DEPS=("froide" "@okfde/filingcabinet")
FROIDE_PEERS=()

ALL=("$MAIN" "${REPOS[@]}")

export UV_PYTHON="3.13"

if [[ $(basename "$PWD") == "$MAIN" ]]; then
  # make sure we're starting from the main project's parent dir,
  # even when executed from main project
  cd ..
fi

check_versions() {
  if ! command -v uv > /dev/null 2>&1 || ! command -v pnpm > /dev/null 2>&1 ; then
    echo "You need python, uv and pnpm 9 installed."
    exit 1
  fi

  if [[ "$(pnpm --version)" != 9.* ]]; then
    echo "You need to have pnpm v9 installed, but are using $(pnpm --version)."
    exit 1
  fi
}

# Pull the current branch from its configured upstream, falling back to origin.
# Using the upstream (rather than hardcoding `origin`) means a sibling checkout
# repointed at a different remote survives a devsetup re-run -- see
# scripts/froide-source.sh, which switches froide between okfde and the fork.
pull_current() {
  local upstream
  if upstream="$(git rev-parse --abbrev-ref '@{upstream}' 2>/dev/null)"; then
    git pull --autostash "${upstream%%/*}" "${upstream#*/}"
  else
    git pull origin --autostash "$(git branch --show-current)"
  fi
}

# GitHub owner to clone a sibling repo from. Must match the git source pinned in
# pyproject.toml: the editable sibling checkout overrides that pin, so cloning
# froide-fax from okfde silently runs code without AT's changes (FaxOverride).
repo_owner() {
  case "$1" in
    froide-fax) echo fin ;;
    *) echo okfde ;;
  esac
}

pull() {
  echo "Cloning / installing $MAIN"

  if [ ! -d $MAIN ]; then
    git clone git@github.com:fin/$MAIN.git
  else
    pushd $MAIN
      pull_current
    popd
  fi

  for name in "${REPOS[@]}"; do
    if [ ! -d $name ]; then
      git clone git@github.com:$(repo_owner "$name")/$name.git
    else
      pushd $name
        pull_current
      popd
    fi
  done
}

dependencies() {
  echo "Creating virtual environments and installing dependencies..."

  if ! command -v prek > /dev/null 2>&1; then
    echo "prek is not installed. Run \`uv tool install prek\` to fix this. Make sure \`$(uv tool dir)\` is in your \$PATH. If it is not, run \`uv tool update-shell\`."
    exit 1
  fi

  for name in "${ALL[@]}"; do
    pushd "$name"

    uv sync --all-extras

    # uv sync --all-extras covers the dev dependency group, so pytest-asyncio and
    # friends come along. The Stripe CLI cannot: it is a system binary installed
    # by .devcontainer/Dockerfile. Warn rather than fail -- it is only needed for
    # `pytest -m stripe`, which is deselected by default.
    if ! command -v stripe >/dev/null 2>&1; then
      echo "note: stripe CLI not found. Stripe tests (pytest -m stripe) need it;" >&2
      echo "      rebuild the devcontainer to pick it up from .devcontainer/Dockerfile." >&2
    fi
    if [ -e ".pre-commit-config.yaml" ]; then
      prek install
    fi

    popd

    install_editables "$name"
  done
}

install_editables() {
  local name=$1
  local editables=()
  local install_args=()

  if [[ $name == "froide" ]]; then
    editables=("django-filingcabinet")
  elif [[ $name == "$MAIN" ]]; then
    editables=("${REPOS[@]}")
    install_args=(--config-setting editable_mode=compat)
  else
    return 0
  fi

  pushd "$name"
  source .venv/bin/activate

  for project in "${editables[@]}"; do
    uv pip install -e "../$project" "${install_args[@]}" --no-deps
  done

  if [[ $name == "$MAIN" ]]; then
    # The browser for the Playwright tests. Per-user (~/.cache/ms-playwright)
    # and tied to the venv's playwright version, so it is installed here
    # rather than in the image; the system libraries it needs come from
    # .devcontainer/Dockerfile. Headless shell only: pytest runs headless.
    # Warn rather than fail -- only the browser tests need it.
    if ! python -m playwright install chromium-headless-shell; then
      echo "note: playwright browser install failed; browser tests will error." >&2
      echo "      Missing system libraries? Rebuild the devcontainer, or run" >&2
      echo "      sudo .venv/bin/python -m playwright install-deps chromium" >&2
    fi
  fi

  deactivate
  popd
}

upgrade_backend_repos() {
  pushd $MAIN
  # Upgrade our repos in uv.lock, but keep their editable installs in the venv
  uv sync --all-extras --inexact ${REPOS[@]/#/--no-install-package } ${REPOS[@]/#/--upgrade-package }
  popd
}

frontend() {
  pnpm_version=$(pnpm --version)

  if [[ $pnpm_version != 9.15* ]]; then
    echo "You need to have pnpm@^9.15 installed"
    exit 1
  fi

  echo "Installing frontend dependencies..."

  # we need to link globally since local linking adjusts the lockfile

  # Install and link all frontend packages
  for name in "${FRONTEND_DIR[@]}"; do
    pushd "$name"
    pnpm link --global
    pnpm install
    popd
  done

  # Link froide peer dependencies
  for name in "${FROIDE_PEERS[@]}"; do
    pushd "$name"
    pnpm link --global "froide"
    popd
  done

  # Setup main project and link dependencies
  pushd "$MAIN"
  pnpm install
  link_frontend_repos
  popd
}

link_frontend_repos() {
  for name in "${FRONTEND[@]}"; do
    pnpm link --global "$name"
  done
}

upgrade_frontend_repos() {
  pushd "$MAIN"
  pnpm update "${FRONTEND[@]}"
  link_frontend_repos
  popd
}

messages() {
  source $MAIN/.venv/bin/activate
  # one -l per locale: "-l de,de_AT" is taken as a single (nonexistent) locale
  # and compiles nothing, without an error
  python $MAIN/manage.py compilemessages -l de -l de_AT -i node_modules -i .venv
}

forall() {
  echo "Executing '$@' in all repos"

  for name in "${ALL[@]}"; do
    pushd $name
      "$@"
    popd
  done
}

help() {
  echo "Available commands:"
  echo "setup: setup / update all repos"
  echo "forall: run command in all repos"
}


if [ -z "$1" ]; then
  check_versions
  pull
  dependencies
  frontend
  messages

  echo "Done!"
else
  if [[ $(type -t "$1") == function ]]; then
    "$@"
  else
    help
    exit 1
  fi
fi
