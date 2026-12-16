# K9 전용 변경 (lovesbank)

기반: G4iwnl/openpilot g4-2026, 커밋 0a9e2399fb4d562502a89bfec7b26a9495c4cf28

## 1. 앞차 회피 (고속도로)
- openpilot/selfdrive/controls/lib/desire_lib/lead_avoid.py (새 파일): 판단부
- openpilot/selfdrive/controls/lib/desire_helper.py: `_k9_lead_avoid()` 추가. 판단 결과를 기존 원격 차선 변경 요청(remote laneLeft/laneRight) 자리에 넣음. 실행·옆 차선 안전 확인은 기존 FSM 그대로
- 설정 K9LeadAvoidMode (common/params_keys.h, selfdrive/carrot_settings.json "조향일반"): 0 끔, 1 판단만 기록(기본), 2 자동 차선 변경
- 판단 기록: modelV2.meta.desireLog 끝에 " |K9AV:..." 2초간 표시

## 2. 외부 전송: 자동은 끔, 수동만 허용
- 당근웹 "로그 보내기"를 직접 누를 때만 진단 로그 전송(carrot_man.py tmux_send, manual=True)
- openpilot/selfdrive/carrot/k9_privacy.py (새 파일): BLOCK_EXTERNAL_REPORTS = True
- carrot_man.py(진단 로그 업로드 4곳), server/services/popular_values.py, heartbeat.py, auto_update.py(cwp 알림), cweb_push.py, recovery/server.py
- 다시 켜려면 k9_privacy.py와 recovery/server.py의 값을 False로

## 되돌리기
installer.comma.ai/G4iwnl/g4-2026 로 다시 설치
