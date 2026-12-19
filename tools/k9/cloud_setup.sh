#!/usr/bin/env bash
# 클라우드 K9 분석 시스템 한 번에 다시 깔기 (작업 공간이 비었을 때·30일마다).  사용: bash cloud_setup.sh
# 이미 있는 것은 건너뜀(중복 설치 안 함). 원본 로그는 받기만 하고 고치지 않음.
set -u
H=/home/claude; B=$H/K9_Cloud; SRC=$H/k9v1
echo "[1/5] 파이썬 분석 엔진"
need=""; for m in numpy pandas scipy sklearn matplotlib plotly polars pyarrow duckdb optuna pytest ruff mypy coverage capnp zstandard zmq av; do python3 -c "import $m" 2>/dev/null || need="$need $m"; done
if [ -n "$need" ]; then
  pip install -q --break-system-packages numpy pandas scipy scikit-learn matplotlib plotly polars pyarrow duckdb optuna pytest pytest-timeout pytest-cov ruff mypy coverage pycapnp zstandard pyzmq av 2>&1 | grep -v WARNING | tail -2
fi
echo "[2/5] 소스 k9-1.0.0"
if [ ! -e $SRC/.git ]; then git clone -q --filter=blob:limit=5m -b k9-1.0.0 https://github.com/lovesbank/openpilot $SRC && (cd $SRC && git remote rename origin k9); fi
(cd $SRC && git checkout -q k9-1.0.0 && git pull -q k9 k9-1.0.0; git log -1 --format='  %h %s')
echo "[3/5] 실행기·폴더"
mkdir -p $B/DRIVING_LOGS/ORIGINAL $B/LOG_ANALYSIS $B/PARAMETER_OPTIMIZATION
cat > $B/k9.sh <<'EOS'
#!/usr/bin/env bash
B=/home/claude/K9_Cloud; SRC=/home/claude/k9v1; export K9_BASE=$B OP_ROOT=$SRC
case "$1" in
  sync) mkdir -p $B/DRIVING_LOGS/ORIGINAL; n=0
    for a in $(gh api repos/lovesbank/K9-Claude-Development/releases/tags/drivelogs --paginate -q '.assets[] | "\(.id)|\(.name)"'); do
      id=${a%%|*}; nm=${a#*|}; [ -e "$B/DRIVING_LOGS/ORIGINAL/$nm" ] && continue
      gh api -H "Accept: application/octet-stream" repos/lovesbank/K9-Claude-Development/releases/assets/$id > "$B/DRIVING_LOGS/ORIGINAL/$nm.part" && mv "$B/DRIVING_LOGS/ORIGINAL/$nm.part" "$B/DRIVING_LOGS/ORIGINAL/$nm" && n=$((n+1))
    done; echo "새로 받은 파일 $n개";;
  update) cd $SRC && git checkout -q k9-1.0.0 && git pull -q k9 k9-1.0.0 && git log -1 --format='소스 %h %s';;
  table|anomaly|frame|optimize|can|plot|stats) exec python3 $SRC/tools/k9lab/k9extra.py "$@";;
  check) shift; exec python3 $SRC/tools/k9lab/k9check.py check "$@";;
  backup) D=$(date +%Y%m%d); W=/tmp/k9bk; rm -rf $W; mkdir -p $W
    git clone -q --depth 1 -b cloud-backup https://github.com/lovesbank/K9-Claude-Development $W/r || { echo 백업 실패; exit 1; }
    (cd /home/claude && tar --exclude='*.npz' -czf $W/r/work/k9cloud-work-$D.tar.gz K9_Cloud/k9.sh K9_Cloud/LOG_ANALYSIS K9_Cloud/PARAMETER_OPTIMIZATION xcheck 2>/dev/null)
    ls -t $W/r/work/*.tar.gz | tail -n +4 | xargs -r git -C $W/r rm -q   # 최근 3개만
    (cd $W/r && git add -A && git -c user.name=lovesbank -c user.email=lovesbank@users.noreply.github.com commit -qm "backup $D" && git push -q origin cloud-backup) && echo "작업 백업 완료 $D"
    L=/home/claude/k9restore/logs; [ -e $L/.git ] || git clone -q --depth 1 -b cloud-logs https://github.com/lovesbank/K9-Claude-Development $L || exit 1; n=0
    for f in $B/DRIVING_LOGS/ORIGINAL/*rlog*; do [ -e "$L/ORIGINAL/$(basename $f)" ] || { cp -L "$f" $L/ORIGINAL/; n=$((n+1)); }; done
    (cd $L && git add -A && git -c user.name=lovesbank -c user.email=lovesbank@users.noreply.github.com commit -qm "logs $D" && git push -q origin cloud-logs) >/dev/null 2>&1; echo "로그 백업 새로 $n개";;
  *) exec python3 $SRC/tools/k9lab/k9lab.py "$@";;
esac
EOS
chmod +x $B/k9.sh
S=$H/K9_Development_System; mkdir -p $S/K9_Log_Analyzer $S/K9_Optimization $S/K9_Validation/reports $S/K9_Documentation
ln -sfn $SRC $S/K9_Source; ln -sfn $B/DRIVING_LOGS/ORIGINAL $S/K9_Log_Analyzer/logs; ln -sfn $B/LOG_ANALYSIS/K9LAB $S/K9_Log_Analyzer/analysis
ln -sfn $SRC/tools/k9lab $S/K9_Log_Analyzer/scripts; ln -sfn $B/PARAMETER_OPTIMIZATION $S/K9_Optimization/optuna; ln -sfn $SRC/.claude/agents $S/K9_AI_Agents
echo "[4/5] 로그·작업 되살리기(비공개 저장소 cloud-logs·cloud-backup 브랜치) + 새 로그 받기(drivelogs)"
if [ ! -e $H/k9restore/logs/.git ]; then git clone -q --depth 1 -b cloud-logs https://github.com/lovesbank/K9-Claude-Development $H/k9restore/logs; fi
for f in $H/k9restore/logs/ORIGINAL/*; do [ -e "$B/DRIVING_LOGS/ORIGINAL/$(basename $f)" ] || ln -s "$f" $B/DRIVING_LOGS/ORIGINAL/; done
if [ ! -e $B/LOG_ANALYSIS/K9LAB ]; then
  git clone -q --depth 1 -b cloud-backup https://github.com/lovesbank/K9-Claude-Development $H/k9restore/work && \
  tar -xzf "$(ls -t $H/k9restore/work/work/*.tar.gz | head -1)" -C $H --skip-old-files K9_Cloud/LOG_ANALYSIS K9_Cloud/PARAMETER_OPTIMIZATION xcheck 2>/dev/null
fi
bash $B/k9.sh sync
echo "[5/5] 확인"
n=$(ls $B/DRIVING_LOGS/ORIGINAL | grep -c rlog); echo "  로그 $n구간"
cd $SRC && OP_ROOT=$SRC K9_TEST_RUNNER="python3 tools/k9lab/stub/run_tests.py" bash tools/k9/check.sh 2>&1 | tail -1
[ "$n" -gt 0 ] && timeout 600 bash $B/k9.sh table --budget 500 | tail -1
echo "끝. 실행: bash $B/k9.sh <명령>  (설명 $SRC/tools/k9lab/README.md)"
