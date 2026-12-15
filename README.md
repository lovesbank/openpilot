# openpilot — K9 CarrotPilot 통합 개발 저장소

기아 더 K9 + Comma 3X + CarrotPilot 설정 분석 및 최적화를 위한 저장소입니다.

## 구성

| 폴더 | 목적 |
|---|---|
| `upstream/openpilot` | 원본 CarrotPilot (G4iwnl/openpilot, g4-2026 브랜치). 서브모듈로 연결되며 커밋 `0a9e239`에 고정됩니다. |
| `K9_Log_Analyzer/` | 당근웹 주행로그 분석 도구 (조향, 속도, 차선, GPS/IMU, CAN, 이상 구간 탐지) |
| `Parameter_Optimization/` | 설정값 수집, 후보 생성, 조합 비교, 롤백 설정 보존 |
| `Curve_Ramp_Analysis/` | 커브·램프 사전 감속, 곡률별 진입 속도, 감속 프로파일 후보 |
| `Validation/` | 리플레이·시뮬레이션 검증 결과와 실차 검증 계획 |
| `Reports/` | 주행로그 분석 보고서, 최적 설정값 보고서, 변경 이력 |

## 주의
- 주행로그 원본, 카메라 영상, GPS 개인정보는 이 저장소에 올리지 않습니다 (`.gitignore`로 제외).
- 인증 정보와 비밀번호는 올리지 않습니다.
- 조향 및 제동 관련 설정은 검증과 승인 전에는 실차에 적용하지 않습니다.
- 시뮬레이션 결과와 실차 검증 결과는 구분해서 기록합니다.

## 라이선스
- 원본 `upstream/openpilot`의 라이선스 조건은 원저장소를 따릅니다. 재배포 전에 확인이 필요합니다. (`UPSTREAM.md` 참고)
