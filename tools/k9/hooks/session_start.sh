#!/usr/bin/env bash
# SessionStart: 현재 상태를 Claude에게 알려 줌(표준출력이 맥락으로 들어감)
cd "$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
echo "[K9] 브랜치: $(git branch --show-current 2>/dev/null)  커밋: $(git log -1 --format='%h %s' 2>/dev/null)"
echo "[K9] 최근 변경:"; git log -5 --format='  %h %ad %s' --date=short 2>/dev/null
n=$(git status --short 2>/dev/null | wc -l); echo "[K9] 아직 안 올린 변경 파일: $n개"
echo "[K9] 규칙: CLAUDE.md 먼저 읽기 · 올리기 전 bash tools/k9/check.sh · 조향·제동 값은 진욱님 승인 · 로그·영상·GPS 공개 금지 · 기준 브랜치(k9-1.0.0, k9) push는 진욱님 승인"
