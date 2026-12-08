#!/usr/bin/env bash
set -euo pipefail
test -f .migration/READY
test "$(find .migration -maxdepth 1 -name 'part-*.bin' | wc -l)" = 29
cat .migration/part-*.bin > "$RUNNER_TEMP/Gaia_v28_data_world.zip"
printf '%s  %s\n' '95ed992bc7033559ec3a8adba7ca4ed9daa7281981bb4116c9e5984ed20c6e19' "$RUNNER_TEMP/Gaia_v28_data_world.zip" | sha256sum -c -
python tools/rebuild_gaia.py "$RUNNER_TEMP/Gaia_v28_data_world.zip"
python -m pip install --only-binary=:all: numpy==2.2.6 Pillow==11.3.0
(cd tools/gaia_geography && python -m unittest -q)
echo GAIA_BASE_188_PASS
git fetch origin refs/heads/research/gaia-qa03c
test "$(git rev-parse FETCH_HEAD)" = d5b0bb9e5cc757dcd22d77524add08413b3786c2
for f in mixture_reference.py test_qa03_mixture.py GAIA_QA_03C.md; do
  git show FETCH_HEAD:tools/gaia_geography/"$f" > tools/gaia_geography/"$f"
done
(cd tools/gaia_geography && python -m unittest -q)
echo GAIA_COMBINED_197_PASS
git fetch origin main
test "$(git rev-parse origin/main)" = 5d9313556b81c1598129cd951b869efcfa620380
git worktree add --detach "$RUNNER_TEMP/gaia-final" origin/main
mkdir -p "$RUNNER_TEMP/gaia-final/tools"
find tools/gaia_geography -name __pycache__ -type d -prune -exec rm -rf {} +
cp -a tools/gaia_geography "$RUNNER_TEMP/gaia-final/tools/"
cp .migration/README.md "$RUNNER_TEMP/gaia-final/README.md"
cp .migration/verify_github_baseline.py "$RUNNER_TEMP/gaia-final/tools/gaia_geography/"
printf '__pycache__/\n*.py[cod]\n.venv/\n' > "$RUNNER_TEMP/gaia-final/.gitignore"
cd "$RUNNER_TEMP/gaia-final"
python tools/gaia_geography/verify_github_baseline.py --full-snapshot
git add -- README.md .gitignore tools/gaia_geography
git -c user.name=Gaia-CI -c user.email=gaia-ci@users.noreply.github.com commit -m 'Import Gaia QA03B and QA03C (197 tests)'
echo "GAIA_FINAL_TREE $(git rev-parse HEAD^{tree})"
echo "GAIA_FINAL_COMMIT $(git rev-parse HEAD)"
git push origin HEAD:refs/heads/research/gaia-complete
echo GAIA_MIGRATION_READY
