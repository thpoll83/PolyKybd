#!/bin/bash
# The v78 sharp renders on a big machine, in the polykybd-render container. Run from the
# folder that holds PolyKybd, PolyKybdHost and qmk_firmware side by side:
#
#   bash PolyKybd/render/promo_work/scripts/sharp78_server.sh
#
# 1. PolyKybd onto the promo branch (stops if it has local changes), PolyKybdHost and
#    qmk_firmware pulled
# 2. the image built if it is missing; render/out/hero.blend built if it is missing
#    (entry.sh scene)
# 3. the renders (sharp78_container.sh) as you, in the container
# 4. the results tarred, split under GitHub's 100 MB file limit, and pushed to the branch
#    render-out-v78 (an orphan branch with only those parts), for the cloud session to
#    fetch. The tar carries no user or group names (--owner=0 --group=0) and the logs stay
#    behind, so nothing about this machine goes into the public repo. Nothing is installed
#    on the host; git and docker are all it uses.
set -euo pipefail
# the whole script is read before it runs (main below): step 1 may check out a newer copy
# of this very file, and bash would otherwise go on reading the new one mid-run
main() {
BR=feature/practical-meitner-t0rwkx
ROOT=$(pwd)
[ -d PolyKybd ] && [ -d PolyKybdHost ] && [ -d qmk_firmware ] || { echo "run this from the folder with PolyKybd, PolyKybdHost and qmk_firmware" >&2; exit 1; }
cd PolyKybd
[ -z "$(git status --porcelain --untracked-files=no)" ] || { echo "PolyKybd has local changes; commit or stash them first" >&2; exit 1; }
git fetch -q origin $BR && git checkout -q -B $BR origin/$BR
cd $ROOT/PolyKybdHost && git pull -q --ff-only || echo "PolyKybdHost: pull skipped"
cd $ROOT/qmk_firmware && git pull -q --ff-only || echo "qmk_firmware: pull skipped"
cd $ROOT
docker image inspect polykybd-render > /dev/null 2>&1 || docker build -t polykybd-render PolyKybd/render/docker
RUN=(docker run --rm --user "$(id -u):$(id -g)" -v "$ROOT":/work polykybd-render)
if [ ! -f PolyKybd/render/out/hero.blend ]; then
  "${RUN[@]}" scene
fi
echo "hero.blend md5 $(md5sum PolyKybd/render/out/hero.blend | cut -c1-32) (the cloud session's: 6694b38fb4d5bbb5b944b5a61a176122)"
docker run --rm --user "$(id -u):$(id -g)" -v "$ROOT":/work --entrypoint bash polykybd-render \
  render/promo_work/scripts/sharp78_container.sh 2>&1 | tee PolyKybd/render/out/sharp78.log
grep -q "SHARP78 DONE" PolyKybd/render/out/sharp78.log || { echo "renders did not finish" >&2; exit 1; }
# the results onto an orphan branch, in parts under 95 MB
TMP=$(mktemp -d)
tar --exclude='*.log' --owner=0 --group=0 --numeric-owner --mtime='2026-12-16 00:00Z' -C PolyKybd/render/out -cf - sharp78 | split -b 95m - $TMP/sharp78.tar.part.
WT=$(mktemp -d)
git -C PolyKybd worktree add -q --detach $WT
cd $WT
git checkout -q --orphan render-out-v78
git rm -rfq . > /dev/null
mv $TMP/sharp78.tar.part.* .
git add sharp78.tar.part.*
git -c user.name="render" -c user.email="render@localhost" commit -qm "v78 sharp renders (tar parts; cat sharp78.tar.part.* | tar x)"
git push -f origin render-out-v78
cd $ROOT; git -C PolyKybd worktree remove --force $WT; rm -rf $TMP
echo "pushed render-out-v78: $(du -sh PolyKybd/render/out/sharp78 | cut -f1)"
}
main "$@"
exit
