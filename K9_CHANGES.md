# K9 전용 변경 (lovesbank)

기반: G4iwnl/openpilot g4-2026, 커밋 0a9e2399fb4d562502a89bfec7b26a9495c4cf28

## 1. 앞차 회피 (고속도로)
- openpilot/selfdrive/controls/lib/desire_lib/lead_avoid.py (새 파일): 판단부
- openpilot/selfdrive/controls/lib/desire_helper.py: `_k9_lead_avoid()` 추가. 판단만 하고 알림 문자열(k9Prompt)을 desireLog에 실음
- 설정 K9LeadAvoidMode (common/params_keys.h, selfdrive/carrot_settings.json "조향일반"): 0 끔, 1 판단만 기록(기본), 2 추월·회피 알림
- 모드 2: 차가 차선을 직접 바꾸지 않음. 알림("왼쪽 추월할까요?" 등) → 운전자가 방향지시등 레버를 켜면 기존 차선 변경 기능이 실행 → 추월 후 "오른쪽으로 복귀할까요?" 알림
  (K9는 CAN으로 방향지시등을 켤 수 없어서 이렇게 함. 조사: LOG_ANALYSIS/REPORTS/K9_BLINKER_CAN_PROBE_20261216.md)
- 알림: cereal/log.capnp EventName k9OvertakeLeft/k9AvoidLeft/k9AvoidRight/k9ReturnRight(@134~137), selfdrive/selfdrived/events.py, selfdrived.py(desireLog의 " |K9AV:PROMPT:" 읽음)
- 판단 기록: modelV2.meta.desireLog 끝에 " |K9AV:..." 2초간 표시

## 1-2. 길가·갓길 정차 차량 비켜가기 (차선 안에서만)
- openpilot/selfdrive/controls/lib/desire_lib/edge_avoid.py (새 파일): 감지(모델 차량 + 레이더 멈춤 + 차선 가장자리 위치) + 비켜가기 폭 계산 + 곡률 보정
- desire_helper.py `_k9_edge_avoid()`: 매 프레임 계산, 차선이 막히면 피할 방향 알림(k9AvoidLeft/Right, 물체당 1회)
- modeld.py: 모드 2일 때만 action.desiredCurvature에 보정값을 더함(prev_action에는 넣지 않음). controlsd 레인리스 경로가 그대로 사용
- 설정 K9EdgeAvoidMode (기본 1 = 판단만 기록): 0 끔, 1 기록, 2 비켜가기 조향. 최대 0.8m, 차선을 넘지 않음, 보정 횡가속 0.6m/s² 이하, 핸들 조작 시 즉시 해제
- 2026-12-17 시뮬레이션 조정: 기본 차선 유지가 중앙으로 되돌리는 힘 때문에 덜 비키던 문제 → 적분 보정(ki 1.2), kp 2.5, 폭 변화 0.6m/s, 횡가속 상한 1.0. 비킬 시간이 부족하면 비켜가기 대신 알림(late). 시뮬레이션(30/60/90km/h, 침범 0.3~1.0m): 간격 0.37~0.62m 확보, 최대 0.65m 비킴(차선 안), 90km/h·1.0m 침범은 알림. 단순 차량 모델 가정이며 실차 검증 전
- 판단 기록: desireLog의 " |K9EV:<상태>:<쪽><거리>/<위치>:off<폭>:dk<보정>"
- 로그 재생(000001e9·ea·ee, 약 103분): 판단 0건(기둥·가드레일 오판 없음). 실제 길가 정차 차량을 지나간 장면이 로그에 없어 동작 검증은 아직 안 됨

## 1-3. 분기 자동 차선변경 시작 거리
- selfdrive/carrot/carrot_serv.py update_auto_turn: 설정 K9AtcForkStartDist(m, 기본 0 = 원래 값). 고속도로·자동차전용도로로 확인된 좌·우 분기에서만 ATC 차선변경 시작 거리를 max(원래 값, 설정)으로 늘림. 차선변경 승인 조건(점선·옆 차·사각지대 등)은 그대로
- 근거: 2026-12-17 주행 000001ef 우측 분기에서 350m 앞에서야 준비 시작 → 운전자가 먼저 핸들 조작 → ATC 취소. 실차 검증 전

## 1-4. 고속도로 램프 최저 속도 (고속도로·국도 구별)
- 설정 K9HighwayRampMin(km/h, 기본 0 = 끔, 권장 68). 고속도로·자동차전용도로와 램프(내비가 확인한 경우, carrot_serv.py atc_controlled_access)에서만 적용. 국도는 기존 AutoCurveSpeedLowerLimit 그대로
- selfdrive/carrot/curve_speed.py: 커브 목표 = max(기존 목표, min(최저 속도, sqrt(2.5/곡률))). 모델 곡률이 실제보다 약 15% 작게 나와 상한을 2.5로 두어 실제 횡가속 약 3.0 이내
- carrot_serv.py: 고속도로에서는 지도 경로 감속(route)도 최저 속도 아래로 내리지 않음
- 로그 재생(tools/sim_ramp.py, 000001ea·ef 램프 5곳, 최저 68): 목표 50~58 → 58~68km/h, 실제 곡률 기준 횡가속 2.3~3.0. 실차 검증 전. 고속도로 판단이 실제 그 램프에서 켜졌는지는 로그로 확인 못 함

## 1-5. 고속도로 분기 앞 감속 속도 설정 등록
- 로그 3건(000001ea·ee·ef) 확인: 이 K9에서는 순정 내비 신호가 전혀 안 들어옴(vehicleNaviAvailable 0%). 경로·ATC는 전부 당근 내비·티맵(외부 경로) → "순정 내비 ATC" 설정은 적용되지 않고 "공통 ATC" 설정이 적용됨
- 공통 쪽 고속도로 분기 속도(AutoTurnControlHighwaySpeed)는 소스가 읽지만 설정 등록이 없어 항상 0이었음 → params_keys.h와 설정 화면에 등록(기본 0, 권장 80). 코드 로직은 원본 그대로

## 2. 외부 전송: 자동은 끔, 수동만 허용
- 당근웹 "로그 보내기"를 직접 누를 때만 진단 로그 전송(carrot_man.py tmux_send, manual=True)
- openpilot/selfdrive/carrot/k9_privacy.py (새 파일): BLOCK_EXTERNAL_REPORTS = True
- carrot_man.py(진단 로그 업로드 4곳), server/services/popular_values.py, heartbeat.py, auto_update.py(cwp 알림), cweb_push.py, recovery/server.py
- 다시 켜려면 k9_privacy.py와 recovery/server.py의 값을 False로

## 되돌리기
installer.comma.ai/G4iwnl/g4-2026 로 다시 설치

## 2026-12-17 시작 화면 그림
- openpilot/selfdrive/assets/img_spinner_comma.png: 쏘렌토 사진+g4Pilot 글자 → K9 사진(글자 없음, 번호판 글자 지움). 800x800 투명 배경 형식 그대로. 프로그램 코드는 변경 없음.
- 2026-12-17 17:55 진욱님 요청(로딩 속도 우선)으로 시작 화면을 영문 "JJ - K9" 글자만으로 변경. 차량 사진·회전 화면은 넣지 않음. 파일: selfdrive/assets/img_spinner_comma.png (800x800, 코드 변경 없음)

## 2026-12-17 외부 전송 완전 차단
- k9_privacy.py BLOCK_MANUAL_REPORTS=True 추가: 자동 전송뿐 아니라 직접 누르는 전송(당근웹 로그 보내기, 복구 모드 로그 보내기, 지원 요청 디스코드, 영상·진단 업로드)도 당근·G4 개발자 서버로 보내지 않음.
- 고친 파일: carrot_man.py, web_upload.py, recovery/server.py, server/services/support_discord.py, server/services/vision_diag.py, server/features/dashcam/upload.py
- 참고: 원본 자동 시험 중 "업로드가 실제로 나가는지" 확인하는 시험(test_web_upload*, test_g4_upload, test_recovery_discord)은 의도대로 실패함. 다시 켜려면 BLOCK_MANUAL_REPORTS=False.

## 2026-12-17 길가 정차 차량 비켜가기: 연구 자료·CAN 실측 반영
- desire_lib/edge_avoid.py: 옆 간격을 속도에 따라 0.6~1.0m, 최소 간격 0.35~0.6m, 대상 범위 0.6m, 횡가속 상한 0.9, 저속 확인 0.8초, 레이더 값 0.2초 정지 시 시작 안 함, 최대로 비켜도 간격 부족하면 알림. 기본값은 계속 모드 1(기록만). 근거: K9_EDGE_RESEARCH_20261217.md

## 2026-12-17 오토크루즈 꺼진 채 시작 + 켜짐/꺼짐 안내
- 기존 기능 확인: 핸들 CANCEL = 오토크루즈 자동 켜짐 멈춤(유지), RES·SET·+/- = 다시 켜짐.
- 새 설정 K9AutoCruiseStartOff(기본 1, 오토크루즈 메뉴): 시동 직후 CANCEL을 누른 것과 같은 상태로 시작. 0이면 원래 동작. AutoCruiseControl이 0이면 영향 없음.
- 화면 안내 추가: "오토크루즈 켜짐" / "오토크루즈 꺼짐"(EventName k9AutoCruiseOn @138, k9AutoCruiseOff @139).
- 주의: 꺼진 상태(CANCEL 상태)에서는 원본 로직상 경로 자동 차선변경(오른쪽 점선 재시도)과 소프트홀드도 멈춤. 고속도로에서는 RES 또는 +/- 로 켠 뒤 사용.
- 고친 파일: common/params_keys.h, selfdrive/car/cruise.py, cereal/log.capnp, selfdrived/events.py, selfdrived/selfdrived.py, selfdrive/carrot_settings.json

## 2026-12-17 소스 교차 점검에서 고친 것
- edge_avoid.py: 운전자가 핸들을 잡았거나 차선 변경 중·조향 제어 꺼짐이면 비켜가기 보정을 즉시 0으로(이전에는 약 1초 동안 중앙 복귀 보정이 남아 운전자·차선변경과 반대로 조향할 수 있었음. 모드 2에서만 해당, 기본 모드 1은 영향 없음). 쓰지 않는 import 제거.
- carrot_serv.py: 고속도로 램프 최저속도(K9HighwayRampMin)가 지도 경로 감속을 올릴 때 지도 값 + 10km/h 까지만 올림(급한 회전 램프 앞 여유 확보).
- 실주행 로그(2026-12-17 k9 브랜치 16분): 파이썬 오류·멈춘 프로세스 없음, K9 판단 기록 정상.

- 2026-12-17 16:16 진욱님 요청으로 K9AutoCruiseStartOff 기본값을 1 → 0으로 변경(켜진 상태로 시작 = 원래 동작). 꺼진 채 시작을 원하면 오토크루즈 메뉴에서 1로.

## 2026-12-17 아이디어 구현(1·3·4·5번, 2번 제외)
- 1번 내 운전 배우기: selfdrive/carrot/k9_curve_learn.py(반경별 옆 방향 가속 학습) + carrot_man.py(_k9_curve_learn) + curve_speed.py(budget_fn). 설정 K9CurveLearnMode(0 끔, 1 배우기만[기본], 2 적용), 자료 K9CurveLearnData. 적용은 같은 반경대 자료 5개 이상, 상한 2.15·하한 1.2.
- 3번 분기 차선변경 시작 거리 자동: selfdrive/carrot/k9_exit_assist.py + carrot_serv.py. 설정 K9AtcForkAuto(기본 0). 카메라가 본 도로 끝 거리로 남은 차로 수 계산, 차로당 12초. 티맵 현재 차로 값은 실제와 안 맞아 쓰지 않음.
- 4번 진출 틈 만들기: k9_exit_assist.GapMaker + carrot_serv.py(속도 원인 k9gap). 설정 K9AtcGapMode(0 끔, 1 판단만[기본], 2 감속 적용: 8km/h, 최저 60, 15초까지).
- 5번 주행 성적표: 분석 도구 tools/drive_report.py(브랜치 밖, PC·클라우드). 내 운전 배우기 오프라인 분석: tools/learn_my_driving.py
- 시험: tools/test_k9_new.py 통과, 기존 자동 시험 결과 변경 없음. 실차 검증 전.

## 2026-12-17 영광 나들목 진출 분석과 반영
- 로그 000001f0 구간 9~10: 분기 차선변경은 699m 전에 준비 시작(K9AtcForkStartDist 700 작동). 당시 맨 오른쪽 차로라 옮길 차로가 없어 27초 대기, 진출 차로가 열린 직후(약 180m 전) 운전자가 핸들을 밀어 시작. 운전자 손 힘을 지우고 재생하면 기존 코드도 0.1초 뒤(143m 전)에 스스로 시작.
- 대기 중 화면 표시가 없었음(원본 알림 크기 none) → 알림 추가: k9ExitWaitRight @140, k9ExitWaitLeft @141 ("오른쪽 진출 준비 중" 등), selfdrived.py.
- 당근 원본 carrot-wip 수정 5건 반영(afc2518, a5350e3, fc3d9d1, 61cd4b8, 44540dd): 경로 커브 감속 계산 교체, ATC 실선 뒤 1초 대기 삭제·새 차로 재확인. 같은 장면 재생에서 차선변경 시작이 143m 전 → 169m 전(1.3초 빨라짐).

## 2026-12-17 진출 차로 일찍 들어가기(K9ExitEarly, 기본 1)
- desire_helper.py: 고속도로 분기에서 (1) 진출 차로가 아직 안 열렸으면(옆 차선 줄 없음 + 도로 끝까지 3.2m 미만) 갓길 쪽 차선변경을 시작하지 않고 대기, (2) 도로 끝이 3초 전보다 0.8m 이상 넓어지고 3m 이상이면 진출 차로가 열린 것으로 보고 시작 조건 인정.
- 영광 나들목 로그 재생(손 힘 제거): 깜박이 없음 169m 전 시작(차 카메라가 점선으로 읽은 뒤), 운전자가 깜박이를 미리 켠 경우 247m 전 시작(진출 차로가 열리는 즉시). 원본은 깜박이를 미리 켜면 698m 전에 갓길(폭 2.9m) 쪽으로 시작하던 것을 막음.
- 미해결: 깜박이 없이 247m 전에 시작하려면 차 카메라가 실선으로 읽는 동안 넘어가야 함(약 4초). 아직 구현하지 않음.

- 2026-12-17 17:45 시작 화면 그림에 진욱님 로고 글자(JJ, 원 제외) + "- K9"을 차 아래에 추가(글자 높이 같게). 파일 img_spinner_comma.png만 변경.

## 2026-12-17 나들목 기억 (기록 전용)
- 새 파일 selfdrive/carrot/k9_exit_memory.py, desire_helper.py `_k9_exit_memory`. 설정 K9ExitMemMode(0 끔, 1 기록만, 기본 1), 저장 K9ExitMemData(최대 30곳, 약 2KB).
- 고속도로 분기에서 진출 차로가 넓어진 뒤 실제로 그쪽 차선변경이 끝나면 그 지점(GPS·남은 거리)을 저장하고, 다음 통과 때 로그(desireLog `K9XM:HIT`)에만 표시. 차선변경 동작은 바꾸지 않음.
- 처음 만든 "저장 지점에서 실선이어도 진입"(모드 2)은 넣지 않음: 진로변경제한선(백색실선) 횡단은 도로교통법 제14조 제5항 위반이고, 당근 원본도 오른쪽 자동 차선변경은 점선 확인 후에만 허용함.
- 부하: 분기 안내가 있을 때만 계산, 저장은 새로 배웠을 때 한 번. 영광IC 로그 재생에서 한 번 처리 평균 0.24ms(끔 0.24ms와 차이 없음, 모델 주기 50ms).
- 검증: 로그 000001f0 구간 9~10 재생에서 모드 0과 1의 차선변경 시점이 완전히 같음. 단위 시험 통과. 관련 시험 실패 목록은 변경 전과 동일(29건, 시험 환경 한계로 원래 실패). 실차 검증 전.

## 2026-12-17 K9 NOO 관찰기 (기록 전용)
- 새 파일 selfdrive/carrot/k9_noo.py, desire_helper.py `_k9_noo_observe`. 설정 K9NooMode(0 끔, 1 기록, 기본 1). 차를 움직이지 않음.
- 고속도로(티맵 제한속도 100 이상 + 60km/h 넘게 주행)에서 분기·진출 2km 전부터, 경로 쪽으로 한 차로 미리 옮길 수 있는지를 매 주기 판단해 desireLog에 `K9NOO:<L|R>:<남은거리>:<GO|OK|SOLID|NOLINE|NOLANE|BSD|SIDE|FRONT|HAND|EXIT|LC>`로 남김.
- 배경(당근 원본 조사): 원본에 같은 기능 'ATC pre-lane move'(AtcPreLaneChange: 분기 2km 전부터 한 차로씩 이동 + 왼쪽 자동 ATC)가 2026-12-07(1cf4947)에 들어왔다가 12-11(0bf62ed, PR622)에 삭제됨. 삭제 이유는 커밋·기록에 없음.
- K9에서 원본 조건이 안 되는 이유: 원본 자동 시작 조건(atc_inputs_clear)은 tbtRearInputsAvailable(뒤쪽 거리 신호)과 laneLineInfoMonoTime(차선 종류 시각)을 요구하는데 K9 로그에서는 둘 다 항상 없음(6010/6010). 차선 종류도 0/1만 들어옴(색 구분 10/15/30/35 없음). 그래서 K9의 오른쪽 자동 ATC는 '새 차로가 나타남' 경로로만 시작되고, 왼쪽은 운전자 확인 필요.
- 재생 검증(로그 5묶음): 모드 0과 1의 차선변경 상태·desire 해시 동일. 처리 시간 차이 없음(평균 0.21~0.32ms). 관찰 예: 고창담양 좌측 분기는 1976m 전부터 GO(실제 시작 324m), 판교 우측 분기는 1688m 전 GO.
- 실제 적용(모드 2)은 넣지 않음: K9는 뒤에서 빠르게 오는 차를 후측방 경고로만 알 수 있어, 여수 주행 기록으로 BSD·GO 판단을 확인한 뒤 결정. 원본 복원 작업본은 보관(k9noo_restore_pr622_wip.patch).

## 2026-12-17 K9 NOO 미리 차로 옮기기: 적용 단계(모드 2) 추가
- K9NooMode 0 끔 / 1 기록만(기본) / 2 적용. 콤마 3X 본체만으로 동작(규칙 방식, 젯슨·eGPU 불필요).
- 모드 2: 고속도로(티맵 제한속도 100 이상, 60km/h 넘게 주행) 분기·진출 2km~150m 전에서 경로 쪽 끝 차로가 아니면 한 차로씩 이동(왼쪽 포함).
  조건: 차량 카메라 점선(0), 콤마 카메라가 옆 차로 줄을 1초 이상 봄, 차선변경 가능, 후측방 경고 없음(최근 2초 포함), 옆 차로 레이더 물체 없음, 앞쪽 간격, 핸들 힘 없음·조향각 15도 이내, 깜빡이·오토크루즈 꺼짐 상태 아님, 더 앞선 출구 없음.
  조건 1초 유지 → 화면 예고("곧 왼쪽/오른쪽으로 차로 변경 · 뒤를 확인하세요", 알림음) → 2초 더 유지되면 기존 '원격 차선변경 요청' 경로(desire_helper remote laneLeft/laneRight)로 요청. 시작 뒤 10초 쉼.
  왼쪽 분기 안내 중(fork left)에는 원본이 운전자 확인을 요구하므로, NOO가 요청한 1초 동안만 그 요구를 풀어 줌(_k9_noo_frames).
- 새 알림 k9NooLeft @142, k9NooRight @143 (log.capnp, events.py, selfdrived.py).
- 한계: K9는 뒤에서 빠르게 오는 차를 후측방 경고 신호로만 앎(원본이 요구하던 뒤쪽 거리 신호 없음). 깜빡이 자동 점등 없음. 진욱님이 예고 때 뒤를 확인하고 위험하면 핸들로 취소하는 조건으로 추가(2026-12-17 진욱님 요청).
- 가상 재생(기록된 입력으로 판단부만 실행, 차가 실제로 옮겨 가지는 않음): 고창담양 왼쪽 분기 1920m 전에 시작(실제 주행은 324m), 판교 오른쪽 분기 1647m 전에 시작, 영광IC(이미 끝 차로)는 모드 0과 완전히 같음. 모드 0·1은 해시 동일. 평균 0.24ms.
- 실차 검증 전. 기본값은 1이라 직접 2로 바꿔야 움직임.

- 2026-12-17 19:15 진욱님 요청으로 K9NooMode 기본값을 1 → 2로 변경(깜빡이를 켜지 않아도 예고 2초 뒤 스스로 차로 변경). 끄려면 설정에서 1 또는 0.

## 2026-12-17 정지 차량 앞 정지 판단부 (가상 시험만, 차에는 연결 안 함)
- 새 파일 selfdrive/carrot/k9_stop_obstacle.py(StopJudge): 차로 가운데 또는 차로 안에서 비켜갈 수 없는 정지 차량 앞 6m에 멈추는 데 필요한 감속 계산(확인 0.5초, 필요 감속 1.2 이상에서 시작, 최대 3.5). 어디에서도 호출하지 않음 → 차 동작 변화 없음.
- 가상 주행 도구 tools/k9_sim/sim_k9.py: MetaDrive(무료 공개 시뮬레이터, 콤마 본사가 openpilot 시험에 쓰는 것) 위에서 edge_avoid.py(비켜가기) + StopJudge를 닫힌 고리로 실행. 센서는 '실제 위치 + 거리 한계'로 만든 가정값(카메라 70m, 레이더 120/150m).
- 결과: (A) 레이더와 카메라가 함께 볼 때만 감속 → 50km/h 정지 성공, 80·100km/h 충돌(감속 시작 56~59m). (B) 레이더만으로도 감속 → 80·100km/h도 5~6m 앞 정지(감속 시작 136~139m). 갓길·살짝 침범은 A·B 모두 감속 없이 옆 간격 0.76~1.0m로 통과. 차선 절반 걸침은 50km/h 통과(0.63m), 80·100은 B에서만 정지.
- 실제 로그 근거 부족: 전체 로그에서 30km/h 넘게 달리다 정지한 앞차를 만난 경우 1건(85m에서 카메라만 인식, 레이더 표시 없음, 운전자가 제동). 감지 거리 가정은 실차 확인 전.

## 2026-12-17 정지 차량 앞 정지: 차에 연결 (카메라+레이더 둘 다 방식, 진욱님 선택)
- 설정 K9StopObstacleMode 0 끔 / 1 기록만(기본) / 2 적용. carrot_serv.py update_navi에서 판단, 모드 2는 목표 속도 상한(출처 이름 k9stop)으로 반영 → 감속 자체는 기존 가감속 경로가 수행. 직접 제동 명령은 보내지 않음.
- 조건: 레이더 물체(지면 속도 1m/s 미만)와 카메라 차량(확률 0.5 이상, 속도 2m/s 미만)이 같은 위치(앞뒤 6m, 좌우 1.5m)에 있고, 내 차로 선이 둘 다 보이며, 차로 중앙 기준 옆 위치가 '차로 안에서 비켜갈 수 없는' 범위(1.61~1.86m 이내)일 때. 0.5초 확인. 시속 30 이상에서만 새로 시작(저속 정체는 기존 앞차 추종).
- 속도 상한 = 2.5m/s² 감속으로 정지 차량 6m 앞에 설 수 있는 속도. 로그: "[carrot_serv] K9 stop: <상태> ..." (tmux/콘솔), 적용 시 desiredSource에 k9stop.
- 실제 로그 전수 재생(약 223분, tools/k9_sim/stopscan.py): 첫 판에서는 20건 중 12건이 헛발동(시속 60~86으로 달리는 앞차 근처의 정지 레이더 물체를 앞차로 착각) → '카메라가 본 차도 멈춰 있어야 함' 조건 추가 뒤 8건, 모두 시속 1~8의 정체 구간에서 기존 앞차 추종이 같은 차를 잡고 있던 경우. 이후 '시속 30 이상에서만 시작' 추가로 이 8건도 대상에서 빠짐. 고속 헛발동 0건.
- 가상 주행(MetaDrive, 카메라 70m 가정): 차로 가운데 50km/h 5.8m 앞 정지, 70km/h 5.0m 앞 정지, 80 이상은 감속 시작이 늦어 충돌(운전자 제동 필요). 갓길·살짝 침범은 감속 없음.
- 한계: 실차에서 '목표 속도 상한'을 기존 가감속이 얼마나 세게 따라가는지는 미검증(가상 주행은 직접 감속을 가정). 카메라의 정지 차량 인식 거리도 미검증. 실제 로그에 시속 30 넘게 정지 차량을 만난 경우가 1건뿐.

## 2026-12-17 정지 차량 옆 차로로 자동 회피 (K9LeadAvoidMode 3)
- 기존 K9LeadAvoidMode(0 끔/1 기록/2 알림)에 3 추가: '정지 차량, 왼쪽(오른쪽)으로' 알림이 뜬 뒤 1초 동안 그쪽 차로 조건이 계속 맞으면 기존 원격 차선변경 경로(remote laneLeft/laneRight)로 차선변경 요청. desire_helper `_k9_avoid_auto`.
- 조건: 티맵 제한속도 100 이상(고속도로), 차량 카메라 점선(0), 옆 차로 줄 1초 이상 보임, 차선변경 가능, 후측방 경고 없음(최근 2초 포함), 옆 차로 레이더 물체 없음, 앞쪽 간격, 핸들 힘·깜빡이·오토크루즈 꺼짐 없음. 느린 앞차 추월은 자동으로 하지 않음(알림만).
- 중앙선 넘어 비켜가기는 만들지 않음: 반대편 차를 볼 수 있는 센서가 없음(레이더가 다가오는 차를 거의 못 잡고, K9 차량 카메라는 중앙선 노란색을 구분하지 못함 - 차선 종류 0/1만 들어옴). 중앙선 침범은 도로교통법 제13조 위반이고 다른 사용자도 하지 않음. 일반도로 정지 차량은 K9StopObstacleMode(정지)와 알림으로 처리.
- 검증: 판단 함수 단위 시험 10가지(tools/k9_sim/test_avoid_auto.py), 로그 재생에서 모드 0 해시 변화 없음, 관련 시험 실패 목록 변경 전과 동일. 기본값은 1(기록만) 그대로 → 3으로 바꿔야 동작. 실차 검증 전.

## 2026-12-17 중앙선 넘어 정지 차량 비켜가기 (K9CenterPassMode)
- 근거: 도로교통법 제13조 제4항 - 도로의 파손·공사 그 밖의 장애로 도로 우측 부분을 통행할 수 없는 경우 중앙선 좌측 통행 허용(좌측을 확인할 수 있고 반대 방향 교통을 방해하지 않을 것). 진욱님 요청.
- 앞서(19d813b) "반대편 차를 볼 센서가 없다"고 했던 것은 틀렸음: radarState는 마주 오는 차를 걸러 내지만 원시 레이더 목록(liveTracks)에는 남아 있음. K9 로그에서 마주 오는 차를 150~182m에서 잡음(000001ee 구간 6·8, 000001f0 구간 11).
- 변경: modeld.py SubMaster에 liveTracks 추가(최근 0.35초 것만 DH.k9_live_tracks로 넘김). desire_helper `_k9_edge_avoid`가 center_road_ok(티맵 제한속도 100 미만, 왼쪽 후측방 경고·옆 물체·깜빡이 없음)와 마주 오는 차 목록을 EdgeInput으로 전달.
- edge_avoid.py center_mode: 오른쪽 정지 차량 때문에 차로 안으로는 '막힘'이고, 왼쪽 선을 최대 1.2m 넘으면 최소 옆 간격이 나올 때, 시속 30 이하에서 'centerwait' → 왼쪽 0.5~9m 범위에 나를 향해 오는 레이더 물체가 없고 필요한 확인 거리(마주 오는 차 70km/h 가정 × 지나가는 시간 + 20m, 최대 160m)가 1초 이어지면 'centermove'(제자리에 가까운 시속 5로 옮김) → 충분히 옮기면 'center'(시속 12로 지나감). 물체 옆에 닿기 전에 마주 오는 차가 보이면 거두고 다시 기다림.
- carrot_serv: K9 정지 판단이 '막힘/기다림'이면 멈추고, desireLog에 K9EV:centermove면 시속 5, K9EV:center면 시속 12로 상한.
- 설정 K9CenterPassMode 0 끔 / 1 판단만(기본, 조향은 0) / 2 적용. 실제 동작에는 K9EdgeAvoidMode 2와 K9StopObstacleMode 2가 함께 필요.
- 가상 주행(tools/k9_sim/sim_center.py, MetaDrive, 시속 40 접근, 마주 오는 차 60/80km/h): 2/3 걸친 정지 차량 → 멈춘 뒤 마주 오는 차가 지나가길 기다렸다가 왼쪽 선을 0.55~0.6m 넘어 옆 간격 0.63~0.7m로 통과. 차로 거의 다 막음(2.2m 침범) → 정지 후 대기(통과 불가 판단). 레이더가 마주 오는 차를 못 본 경우(가정) → 통과는 했으나 마주 오는 차와 옆 간격 0.61m(위험 사례). 절반 걸침·갓길은 기존대로 차로 안에서 비켜감.
- 한계: 레이더는 굽은 길·언덕 너머, 오토바이·자전거, 같은 방향 왼쪽 차로 뒤차를 놓칠 수 있음. 실차 검증 전. 기존 로그 재생 해시 변화 없음, 관련 시험 실패 목록 변경 전과 동일.

- 2026-12-17 20:50 진욱님 요청으로 기본값 변경: K9EdgeAvoidMode 1→2(차로 안 비켜가기 조향), K9StopObstacleMode 1→2(정지 차량 앞 목표 속도 낮춤), K9CenterPassMode 1→2(중앙선 넘어 비켜가기). 세 기능 모두 실차 검증 전. 이미 기기에 1로 저장된 적이 있으면 1로 남으므로 메뉴에서 확인 필요.

## 2026-12-17 당근웹 도구 브랜치 변경에 새 브랜치가 보이게
- server/features/tools/dispatcher.py: 브랜치 목록·브랜치 변경 전에 `git remote set-branches origin "*"` 실행(4곳). 콤마 설치기가 `--depth=1`(한 브랜치만)로 복제해서 같은 저장소의 다른 브랜치(k9-1.0.0)가 목록에 안 나오던 것을 해결.

## 2026-12-17 시작 화면: K9 사진 + 아래 글자 "JJ - K9" 로 복원 (진욱님 요청)
- openpilot/selfdrive/assets/img_spinner_comma.png 를 c3c817a 때 그림(800x800, 약 210KB)으로 되돌림. 코드 변경 없음.

## 2026-12-17 주행 화면 우측 상단 차량 그림을 K9로 교체 (진욱님 요청)
- openpilot/selfdrive/assets/img_chffr_wheel.png, selfdrive/carrot/web/assets/img_chffr_wheel.png (365x365, 배경 투명). 기존 흰색 SUV 그림 → 시작 화면과 같은 검은 K9. 코드 변경 없음.

## 2026-12-17 설정값을 업데이트로 한 번 넣기 (K9PresetVersion)
- selfdrive/carrot/k9_presets.py + system/manager/manager.py(부팅 때 호출) + params_keys.h(K9PresetVersion).
- 묶음 1: CustomSteerMax 450, CustomSR 140, AutoCurveSpeedFactor 120, TFollowGap4 130, SpeedTFFactor 13, MyDrivingModeAuto 0, MyDrivingMode 3, VehicleNaviAtcHighwaySpeed 80, K9NooMode 2, K9EdgeAvoidMode 2, K9StopObstacleMode 2, K9CenterPassMode 2 (모두 진욱님이 정한 값). 한 번만 적용, 이후 메뉴에서 바꾼 값은 덮어쓰지 않음.
- 실차 미검증(부팅 때 적용되는지 기기에서 확인 필요).

- 2026-12-17 22시: 묶음 1에 진욱님이 차에서 직접 바꾼 값도 기록(AutoBlinkerControl 1, ModelPathIndicator 켬, K9AtcForkStartDist 700, K9HighwayRampMin 68, AutoTurnControlHighwaySpeed 80). 주행 로그 initData에서 확인한 값.

## 2026-12-17 23:10 좌·우회전 전 차로 옮기기 시작 거리 설정 (K9AtcTurnStartDist, 기본 0 = 원래 동작)
- carrot_serv.py update_auto_turn: 일반도로 좌·우회전(xTurnInfo 1·2)의 차선변경 시작 거리를 설정값까지 늘릴 수 있게 함. 0이면 원래(제한속도 50/70/100 → 200/260/350m). 안전 조건 변경 없음.
- 근거: 주행 000001f8 우회전(제한 70, 시속 55): 안내는 1982m 전부터 있었으나 차로 옮기기는 254m에서 시작. 감속은 AutoTurnControlSpeedTurn 0이라 전혀 없었고 16m 전에 진욱님이 브레이크.
- 기본값은 그대로라 이 커밋만으로 동작이 바뀌지 않음. 값은 진욱님 선택 후 묶음으로 올림.
- 2026-12-17 23:15 묶음 2(진욱님 선택): AutoTurnControlSpeedTurn 0→15(좌·우회전 전 시속 15까지 감속), K9AtcTurnStartDist 700. 실차 미검증.
- 2026-12-17 23:30 묶음 3(진욱님 선택): CruiseMaxVals0~3 180/150/115/95 → 130/110/90/75, ComfortBrake 220 → 190. 근거: 12-17 밤 직접 페달 운전 43분(가속 중앙 0.25~0.47, 상위 10% 0.40~0.84 m/s²; 오토크루즈는 출발 때 중앙 1.73). 실차 미검증.
- 2026-12-17 23:35 정정: 묶음 3의 ComfortBrake 190 → 200. 원본 코드가 2.0~3.0으로 묶어서(메뉴 최소 200) 1.9는 쓸 수 없음. 묶음 값이 메뉴 허용 범위 안인지 확인하는 테스트 추가.
- 2026-12-18 05:55 묶음 4(진욱님 지시): CameraYawTrimDeg 0 → -10(-0.10도). 근거: 12-18 고속도로 직선 14분에서 차로 중앙 대비 오른쪽 +8~15cm(오른쪽 여유 66cm/왼쪽 82cm), 우커브 +47cm(오른쪽 여유 4~9cm 6.5초). 기존 모델도 직선 +8cm. 방향·크기는 실차 로그로 확인 필요(반대로 움직이면 +10).
- 2026-12-18 06:25 묶음 5(k9-1.0.0만, 진욱님 지시): SteerActuatorDelay 30 → 20. 근거: 000001fc(카메라 보정 -10 뒤) 커브 안쪽 파고듦 우커브 +39cm·좌커브 -25cm, 학습 지연(liveDelay) 0.15초인데 고정값 0.30초가 우선 적용 중(modeld custom_lat_delay). 실차 미검증. SR은 이 결과를 본 뒤.
- 2026-12-18 07:05 묶음 6(k9-1.0.0만, 진욱님 지시): CustomSR 140 → 133, AutoTurnControlHighwaySpeed 80 → 70. 근거: 커브 안쪽 파고듦(우커브 +39cm·좌커브 -25cm)과 교차로 과회전, 고속도로 분기 진출 차로가 100~150m 전에야 열려 2번 모두 진욱님이 직접 진출(05:16 시속 98·크루즈 꺼짐, 06:40 시속 80·92m에서 시작 직후 손 개입). 묶음 5(SAD 20)와 함께 들어감. 실차 미검증.

## 2026-12-18 저녁: 분기 진출 원인 재분석 + 기록 전용 기능 적용(묶음 7, 진욱님 지시)
- 원인 재분석(로그 429구간, 경로 차선변경 40건): 12-16 이후 분기·진출 차선변경은 모두 손 힘 150 이상과 함께 시작(자동은 12-18 시내 우회전 1건뿐). 순정 g4-2026(0a9e239) 주행 기간도 같음.
  백업 설정(params_backup, 12-16)의 ATC 값은 지금과 4개만 다름(AutoBlinkerControl 0→1, AutoTurnControlSpeedTurn 0→15, 분기 시작 거리 350m→700m, 분기 감속 0→70).
  옛 소프트웨어(5f7b4ef)로 06:40 분기를 재생하면 644m 전에 갓길 쪽으로 차선변경 요청을 미리 켬(K9ExitEarly 0도 같음). 지금은 진출 차로가 실제로 열릴 때(이 분기는 약 115m 전)까지 기다림 → 92m 시작.
- desire_helper.py K9ExitEarly 2 추가: 도로 끝이 0.6m 이상 넓어지는 중이고 2.6m 이상 + 앞쪽 50~75m도 2.8m 이상이면 미리 인정(2초 유지). 06:40 분기 재생 92m → 97m(0.3초). 다른 분기 7곳 재생은 모드 1과 동일(헛시작 0).
- carrot_serv.py K9ForkCancelHold(기본 5 = 0.5초): 분기 안내 중 반대 방향 핸들 힘이 0.5초 이어질 때만 분기 취소(당근 사용자 bin9208 a45b0e2와 같은 규칙). 진행 중인 차선변경은 원래대로 반대 힘에 즉시 멈춤.
- 나들목 기억 모드 2: 기억한 나들목 앞에서 분기 속도 목표를 '열린 거리 ÷ 6초'(최저 55km/h)로 낮춤. 속도 목표만 바꾸고 차선변경 조건은 그대로.
- 내 운전 배우기: 자료를 '커브가 속도를 정한 통과'(진입보다 8% 이상 감속 또는 제한속도 90% 아래)와 그 밖으로 나눔. 낮추기는 앞의 자료 5개 이상일 때만, 기존 자료는 기존 설정보다 높을 때만 사용. 현재 저장 자료로는 변화 없음(100~150m대 중앙 1.38 < 설정 1.58).
- SR·SAD 재분석(5개 설정 조합, 자동조향 약 150분): 실제 회전/목표 배율 SR 140에서 1.01~1.03, SR 129~133에서 0.95. 실제 늦음 0.18~0.27초 → SAD 0.20은 실측과 맞음. 같은 속도(시속 81~83) 완만한 우커브 안쪽 치우침 +26cm(n 7117) → +3cm(n 1586). 값은 그대로 둠(SAD 20·SR 133).
- 묶음 7: K9ExitEarly 2, K9ExitMemMode 2, K9CurveLearnMode 2, K9LeadAvoidMode 2. 모두 로그 재생·단위 시험만 통과, 실차 검증 전.
- 시험: test_k9_curve_learn.py(새로 3건), test_k9_exit_memory, test_k9_presets, test_atc_dashed_lane(142), test_desire_helper(12), test_lane_change_side_obstacles(11), 내비 관련 3묶음 통과.
- 2026-12-18 18:10 묶음 8(진욱님 선택): K9ExitEarly 2 → 0. 분기 안내가 시작되면 진출 차로가 열리기 전부터 차선변경을 미리 요청하는 원본 동작으로 되돌림. 06:40 분기 재생에서는 644m 전에 요청. 새 모델(Scarab)이 넓은 갓길 쪽으로 움직이는지는 실차 미확인.
