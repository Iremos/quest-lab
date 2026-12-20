#!/bin/sh
# Space 업로드용 폴더를 만든다: ./deploy/hf-space/build.sh → space_build/
set -e
cd "$(dirname "$0")/../.."
rm -rf space_build && mkdir space_build
cp deploy/hf-space/app.py deploy/hf-space/README.md deploy/hf-space/requirements.txt space_build/
cp -r qlab web state space_build/
mkdir -p space_build/runs && cp -r runs/hereward_1066 space_build/runs/
find space_build -name __pycache__ -prune -exec rm -rf {} +
echo "space_build/ 준비 완료"
