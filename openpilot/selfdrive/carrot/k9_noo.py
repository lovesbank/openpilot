"""K9 NOO 관찰기(기록 전용, 외부 의존성 없음).

고속도로에서 분기·진출 2km 전부터 '경로 쪽으로 한 차로씩 미리 옮긴다면 지금 시작할 수 있는가'를 판단해 기록만 한다.
차를 움직이지 않는다. 당근 원본이 2026-12-07~12-11에 갖고 있던 'ATC pre-lane move'(AtcPreLaneChange)와 같은 조건 순서다.
K9(구형 CAN)는 원본이 요구하는 뒤쪽 거리 신호(tbtRearInputsAvailable)와 차선 종류 시각(laneLineInfoMonoTime)이 없어
원본 조건으로는 절대 시작되지 않는다. 그래서 K9에서 쓸 수 있는 신호(후측방 경고, 앞 레이더, 카메라 차선)만으로 판단해 본다."""

MAX_DIST_M = 2000.0
CONFIRM_S = 1.0
TYPES = ("fork left", "fork right", "atc left", "atc right")


class NooObserver:
  def __init__(self):
    self.ok_t = 0.0
    self.log = ""

  def update(self, dt, atc_type, dist, highway, lateral_active, lane_change_running, earlier_exit,
             is_last_lane, line_raw, lane_seen_frames, side_available, bsd, bsd_hold, side_object, front_clear, hand):
    """돌려주는 값: 기록 문자열("" = 해당 없음). 형식 K9NOO:<L|R>:<남은거리>:<GO|OK|사유>"""
    self.log = ""
    base = atc_type[:-len(" prepare")] if atc_type.endswith(" prepare") else atc_type
    if base not in TYPES or atc_type.endswith(" canceled") or not highway or not lateral_active or not (0 < dist <= MAX_DIST_M):
      self.ok_t = 0.0
      return ""
    side = 'L' if base in ("fork left", "atc left") else 'R'
    if is_last_lane:
      reason = "LAST"       # 이미 그쪽 끝 차로: 옮길 필요 없음
    elif lane_change_running:
      reason = "LC"
    elif earlier_exit:
      reason = "EXIT"       # 더 앞에 다른 출구가 있음
    elif hand:
      reason = "HAND"       # 운전자가 핸들을 잡고 힘을 줌
    elif line_raw != 0:
      reason = "SOLID"      # 차량 카메라가 실선으로 읽음
    elif lane_seen_frames < 20:
      reason = "NOLINE"     # 콤마 카메라가 옆 차로 줄을 1초 이상 보지 못함
    elif not side_available:
      reason = "NOLANE"
    elif bsd or bsd_hold > 0:
      reason = "BSD"        # 후측방 경고(최근 2초 포함)
    elif side_object:
      reason = "SIDE"       # 옆 차로 레이더 물체
    elif not front_clear:
      reason = "FRONT"      # 옆 차로 앞쪽 간격 부족
    else:
      reason = "OK"
    self.ok_t = self.ok_t + dt if reason == "OK" else 0.0
    if reason == "OK" and self.ok_t >= CONFIRM_S:
      reason = "GO"         # 조건이 1초 이상 이어짐: 원본 기능이라면 여기서 시작
    if reason == "LAST":
      return ""
    self.log = f"K9NOO:{side}:{int(dist)}:{reason}"
    return self.log
