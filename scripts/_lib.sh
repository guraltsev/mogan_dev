# Shared helpers for the Linux scripts. Source it: . "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"
# Layout: <root>/scripts (these), <root>/src (the Mogan clone), <root>/worktrees/<ref> (temporary worktrees).

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MOGAN="$ROOT/src"
WT_ROOT="$ROOT/worktrees"

die() { echo "$(basename "$0"): $*" >&2; exit 1; }

need_mogan() {
  git -C "$MOGAN" rev-parse --git-dir >/dev/null 2>&1 || die "no Mogan clone in $MOGAN (see README.md, 'Setting up src/')"
}

# Fedora packages a build needs from the system; xmake fetches the other libraries itself.
# (Debian/Ubuntu: see src/devel/Develop_on_Linux.md.)
# Qt comes from the system (the change in changes/linux-system-qt/): xmake's own Qt 6.8.3 download fails on
# Fedora 45, where the system qmake 6.11 runs against the downloaded libraries.
#   qt6-qtbase-private-devel: the QWK window frame uses Qt private headers.
#   qt6-qtsvg-devel, qt6-qtnetworkauth-devel, qt6-qtdeclarative-devel: QtSvg, QtNetworkAuth, QtQml/QtQuick.
#   harfbuzz-devel: libmupdf.a needs it, and Qt no longer brings it in.
FEDORA_BUILD_DEPS=(xmake gcc gcc-c++ make cmake ninja-build git curl unzip 7zip
  python3-devel libpng-devel freetype-devel fontconfig-devel mesa-libGL-devel mesa-libEGL-devel libxkbcommon-devel
  qt6-qtbase-devel qt6-qtbase-private-devel qt6-qtsvg-devel qt6-qtnetworkauth-devel qt6-qtdeclarative-devel
  qt6-qttools-devel harfbuzz-devel)

# True on Fedora and its derivatives (ID or ID_LIKE in /etc/os-release); RHEL-likes with Fedora's Qt packaging count too.
is_fedora() {
  [ -r /etc/os-release ] || return 1
  local id id_like
  id=$(. /etc/os-release; echo "${ID:-}"); id_like=$(. /etc/os-release; echo "${ID_LIKE:-}")
  case " $id $id_like " in *" fedora "*) return 0 ;; *) return 1 ;; esac
}

# Applies the Fedora build patch (changes/linux-system-qt/patches/) to the working tree of checkout $1,
# unless it is already applied. Stops if it neither applies nor is applied (the checkout moved on: port the patch).
apply_fedora_patch() {
  local co=$1 p
  is_fedora || return 0
  for p in "$ROOT"/changes/linux-system-qt/patches/0*.patch; do
    if git -C "$co" apply --reverse --check "$p" 2>/dev/null; then continue; fi
    git -C "$co" apply --check "$p" 2>/dev/null || die "the Fedora build patch $p does not apply to $co; port it (changes/linux-system-qt/patches/README.md) or build with --no-fedora-patch"
    git -C "$co" apply "$p" && echo "applied $(basename "$p") to $co"
  done
}

# Stops with the install command for whatever build dependency is missing.
need_build_deps() {
  if is_fedora && command -v rpm >/dev/null && command -v dnf >/dev/null; then
    local missing=() p
    for p in "${FEDORA_BUILD_DEPS[@]}"; do rpm -q "$p" >/dev/null 2>&1 || missing+=("$p"); done
    [ ${#missing[@]} -eq 0 ] || die "missing build dependencies; install them with:
  sudo dnf install ${missing[*]}"
  else
    command -v xmake >/dev/null || die "xmake not found; install it and the build dependencies listed in src/devel/Develop_on_Linux.md"
  fi
}

# Folder name of the worktree for a branch or commit: characters illegal in names become '-'.
wt_path() { printf '%s/%s\n' "$WT_ROOT" "$(printf '%s' "$1" | tr '/:*?"<>| ' '----------')"; }

# Prints the worktree of $1 (a branch checked out there, or a commit at its HEAD), only if it is under $WT_ROOT.
find_worktree() {
  local ref=$1 sha path="" head="" branch="" found=""
  sha=$(git -C "$MOGAN" rev-parse --verify --quiet "$ref^{commit}" 2>/dev/null || true)
  while IFS= read -r line; do
    case "$line" in
      "worktree "*) path=${line#worktree } ;;
      "HEAD "*) head=${line#HEAD } ;;
      "branch "*) branch=${line#branch } ;;
      "")
        if [ -z "$found" ] && { [ "$branch" = "refs/heads/$ref" ] || { [ -n "$sha" ] && [ "$head" = "$sha" ]; }; }; then
          found=$path
        fi
        path="" head="" branch="" ;;
    esac
  done < <(git -C "$MOGAN" worktree list --porcelain; echo)
  case "$found" in "$WT_ROOT"/*) printf '%s\n' "$found" ;; esac
}

# The binary xmake builds for a checkout and mode.
mogan_bin() { printf '%s/build/linux/%s/%s/moganstem\n' "$1" "$(uname -m)" "$2"; }
