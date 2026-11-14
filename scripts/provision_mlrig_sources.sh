#!/usr/bin/env bash
# Run on mlrig with the three complete upstream archives in $1.
set -euo pipefail
archives="$(realpath "${1:?Usage: provision_mlrig_sources.sh ARCHIVE_DIRECTORY}")"
runtime="$HOME/isaac_lab_arena/runtime"
root="$runtime/IsaacLab-Arena-main"
cd "$archives"
# Hashes of complete GitHub archives; never accept the interrupted 10 MB copy.
sha256sum -c <<'HASHES'
7c10243e68d58943e7d7baee0eed02ba22069f002f2278f2c710fd30753cd73a  IsaacLab-Arena-pinned.zip
3c85f8a2914bd0e8ef75cd7c4a739e5f6546a055f6c8b9e12e19bd4c9811a508  IsaacLab-pinned.tar.gz
9d4716387e27ca9d76d8b8bbe141e6536f3704a5ea41ea9726b5b1bbcf0438be  Isaac-GR00T-pinned.tar.gz
HASHES
mkdir -p "$runtime"
exec 8>"$runtime/provision.lock"
flock -n 8 || exit 75
if [[ -e "$root" ]]; then
    echo "Refusing to overwrite existing runtime: $root" >&2
    exit 73
fi
stage="$(mktemp -d "$runtime/.sources.XXXXXX")"
trap 'rm -rf -- "$stage"' EXIT
unzip -q "$archives/IsaacLab-Arena-pinned.zip" -d "$stage"
source_root="$stage/IsaacLab-Arena-12dd2bd73077ac3dd842202c74b152596a806014"
mkdir -p "$source_root/submodules/IsaacLab" "$source_root/submodules/Isaac-GR00T"
tar -xzf "$archives/IsaacLab-pinned.tar.gz" --strip-components=1 -C "$source_root/submodules/IsaacLab"
tar -xzf "$archives/Isaac-GR00T-pinned.tar.gz" --strip-components=1 -C "$source_root/submodules/Isaac-GR00T"
cd "$source_root"
printf '%s\n' \
    'ARENA=12dd2bd73077ac3dd842202c74b152596a806014' \
    'ISAACLAB=e3f7d9ff1f5d7f8280de3ece9000b7117f66bcf4' \
    'GR00T=e29d8fc50b0e4745120ae3fb72447986fe638aa6' > SOURCE_REVISIONS
# Include every extracted regular file, not just VERSION or package metadata.
find . -type f ! -name SOURCE_SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SOURCE_SHA256SUMS
mv "$source_root" "$root"
printf 'SOURCES_VERIFIED=%s\n' "$root"
