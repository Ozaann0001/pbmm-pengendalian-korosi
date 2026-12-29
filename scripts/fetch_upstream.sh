#!/usr/bin/env bash
# Ambil repository upstream pada commit yang dipakai saat serah terima.
set -euo pipefail
dir="${1:-upstream}"
mkdir -p "$dir"
ambil() {
  local repo="$1" commit="$2" path="$dir/${1##*/}"
  [ -d "$path/.git" ] || git clone --filter=blob:none "https://github.com/$repo.git" "$path"
  git -C "$path" checkout --quiet "$commit"
  echo "$repo $(git -C "$path" rev-parse HEAD)"
}
ambil beric7/corrosion_cs_classification f3d098b09784ac7e78b160906952e7bc79940fb1
