"""K9(12-25) 티맵 차로 그림 + 카메라로 센 차로: 먼저 빠지는 차로로 안 가기, 여러 차로면 가운데에서 멈추기. 값은 로그 00000206."""
from types import SimpleNamespace as NS
from openpilot.selfdrive.carrot.k9_noo import CamLane, NooObserver, lane_hold


def pic(avail, at, turn=None, etc=(), visible=True):
  return NS(visible=visible, count=len(avail), currentLane=1, available=list(avail), turnInfo=list(turn or [a or 0x10 for a in avail]),
            etcInfo=list(etc), distanceM=at)


def test_early_exit_lane_is_not_entered():
  p = pic([8, 8, 0], 440)                                   # 31:29 1·2차로 직진, 3차로는 먼저 빠짐. 분기는 1472m
  assert lane_hold(p, 2, False, 1472) == "KEEP"
  assert lane_hold(pic([0, 0, 0x10, 0], 553), 2, False, 548) == ""     # 32:12 그다음 그림: 3차로가 출구 → 옮김
  assert lane_hold(pic([0, 0, 0x10, 0], 463), 3, False, 440) == "KEEP"


def test_middle_lane_is_enough():
  every = pic([8] * 5, 527, etc=[0x80] * 4 + [2])
  assert [lane_hold(every, c, True, 1600) for c in (1, 2, 3, 4)] == ["KEEP", "MID", "MID", ""]
  assert [lane_hold(pic([8, 8, 8], 500), c, True, 1600) for c in (2, 3)] == ["MID", ""]
  assert [lane_hold(pic([8, 8, 8], 500), c, False, 1600) for c in (1, 2)] == ["", "MID"]
  assert lane_hold(pic([4, 4, 0, 0], 1400), 2, True, 1400) == "MID"    # 분기 그림: 1·2차로가 왼쪽 → 2차로에 머묾
  assert lane_hold(pic([4, 4, 0, 0], 1400), 3, True, 1400) == ""
  assert lane_hold(pic([8, 8, 0], 500), 1, False, 1600) == ""          # 1차로에 머물지 않음
  assert lane_hold(pic([0, 0, 16, 16], 500), 3, False, 520) == "MID"


def test_near_fork_without_fork_picture_does_not_stop_in_the_middle():
  assert lane_hold(pic([8] * 4, 100), 2, True, 800) == ""
  assert lane_hold(pic([8, 8, 8, 8, 0], 700, etc=[0x80, 0x80, 0, 0, 2]), 3, True, 800) == ""    # 추천 1·2차로
  assert lane_hold(pic([8, 8, 8, 8, 0], 700, etc=[0x80, 0x80, 0, 0, 2]), 2, True, 800) == "MID"


def test_unknown_or_broken_data_never_blocks():
  p = pic([8, 8, 0], 440)
  assert lane_hold(None, 2, False, 1000) == lane_hold(p, 0, False, 1000) == lane_hold(p, 4, False, 1000) == ""
  assert lane_hold(pic([8, 8, 0], 1700), 2, False, 1472) == ""         # 분기보다 뒤의 그림
  assert lane_hold(pic([0, 0, 0], 100), 2, False, 1000) == lane_hold(pic([8, 8], 1, visible=False), 2, False, 900) == ""
  assert lane_hold(NS(visible=True), 2, False, 1000) == ""


def test_camera_lane_count():
  c = CamLane()
  def run(y, std, n, moving=False):
    for _ in range(n):
      c.update(.05, y, std, moving)
    return c.lane
  assert run(5.6, .3, 10) == 0 and run(5.6, .3, 15) == 2
  assert run(9.0, 2.5, 40) == 2 and run(9.0, 2.5, 30) == 0             # 못 세면 3초까지만 유지
  assert run(2.5, .2, 25) == 1 and run(2.5, .2, 1, moving=True) == 0
  assert run(8.0, .9, 25) == 3 and run(5.6, .3, 25) == 2
  assert run(float('nan'), .3, 70) == 0


def test_hold_stops_noo_and_empty_hold_changes_nothing():
  def go(hold):
    n = NooObserver()
    for i in range(60):
      n.update(.05, "fork right prepare", 1472 - i, True, True, False, False, False, 0, 100, True, False, 0, False, True, False, hold=hold)
      if n.start:
        return n.log
    return n.log
  assert ":START" in go("") and ":TKEEP" in go("KEEP") and ":TMID" in go("MID")


def test_overtake_leaves_route_lanes_only_when_allowed():
  from openpilot.selfdrive.controls.lib.desire_helper import DesireHelper
  dh = DesireHelper()
  dh.k9NooMode, dh.k9NooNavi, dh.k9_navi_lane, dh.k9_cam_lane.lane = 2, 1, pic([0, 16, 16], 500), 2
  keep = lambda t, d, left=True: dh._k9_exit_keep(NS(atcType=t, xDistToTurn=d), left)
  assert keep("fork right prepare", 1500) and not keep("fork right prepare", 1500, left=False)
  assert not keep("fork right canceled", 1500) and not keep("fork right prepare", 15000)
