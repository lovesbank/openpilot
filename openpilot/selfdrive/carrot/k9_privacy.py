"""K9 전용 설정: 개발자·커뮤니티 서버로 보내는 자동 전송을 막는다.

막는 것: 주행 시작 진단 로그(tmux) 업로드(DSM, carrot_logs, G4 서버, 디스코드), 설정 통계(cpv),
기기 IP 보고(cweb_push, heartbeat), 업데이트 알림(cwp notify).
막지 않는 것: 당근웹 "로그 보내기"를 직접 눌렀을 때의 전송(수동), comma 자체 서비스, 지도·모델 다운로드,
사용자가 직접 누르는 영상 업로드·지원 기능, 복구 모드의 로그 보내기 버튼.
다시 켜려면 BLOCK_EXTERNAL_REPORTS = False 로 바꾼다.
"""
BLOCK_EXTERNAL_REPORTS = True
