"""K9 깜빡이 자동: 어느 쪽을 언제 요청하는지(desire_helper._k9_blinker_side)와 controlsd 전달."""
from types import SimpleNamespace as NS
from openpilot.common.realtime import DT_MDL
from openpilot.selfdrive.controls.lib.desire_helper import (DesireHelper, LaneChangeState, LaneChangeDirection,
                                                              BLINKER_NONE, BLINKER_LEFT, BLINKER_RIGHT)
from openpilot.selfdrive.car.voice_indicator import set_k9_blinkers


def _dh(on=1):
  dh = DesireHelper.__new__(DesireHelper)
  dh.k9AutoBlinker = on
  dh._k9_bl_turn, dh._k9_bl_turned, dh._k9_bl_hold = BLINKER_NONE, False, 0.0
  dh.lane_change_state = LaneChangeState.off
  dh.lane_change_direction = LaneChangeDirection.none
  return dh


def _cs(v=15.0, angle=0.0, left=False, right=False, lat=True):
  return NS(vEgo=v, steeringAngleDeg=angle, leftBlinker=left, rightBlinker=right, latEnabled=lat)


def _cm(kind="none", dist=0.0):
  return NS(atcType=kind, xDistToTurn=dist)


def test_lane_change_in_progress():
  dh = _dh()
  dh.lane_change_state, dh.lane_change_direction = LaneChangeState.laneChangeStarting, LaneChangeDirection.left
  assert dh._k9_blinker_side(_cs(), _cm(), True) == BLINKER_LEFT
  dh.lane_change_state, dh.lane_change_direction = LaneChangeState.laneChangeFinishing, LaneChangeDirection.right
  assert dh._k9_blinker_side(_cs(), _cm(), True) == BLINKER_RIGHT
  assert dh._k9_blinker_side(_cs(right=True), _cm(), True) == BLINKER_RIGHT       # 같은 쪽 등(차가 켠 것 포함)은 그대로
  assert dh._k9_blinker_side(_cs(left=True), _cm(), True) == BLINKER_NONE         # 운전자가 반대쪽
  assert dh._k9_blinker_side(_cs(left=True, right=True), _cm(), True) == BLINKER_NONE   # 비상등
  dh.lane_change_state = LaneChangeState.preLaneChange                            # 대기 중(아직 안 움직임)에는 안 켬
  assert dh._k9_blinker_side(_cs(), _cm(), True) == BLINKER_NONE
  dh.lane_change_state = LaneChangeState.laneChangeStarting
  assert dh._k9_blinker_side(_cs(lat=False), _cm(), False) == BLINKER_NONE        # 핸들 보조 꺼짐
  assert dh._k9_blinker_side(_cs(), _cm(), False) == BLINKER_RIGHT                # 오토크루즈만 꺼짐(핸들 보조는 켜짐)
  assert _dh(0)._k9_blinker_side(_cs(), _cm("turn left", 10.0), True) == BLINKER_NONE   # 설정 끔


def test_turn_starts_near_and_holds_until_wheel_returns():
  dh = _dh()
  assert dh._k9_blinker_side(_cs(v=14.0), _cm("turn right", 200.0), True) == BLINKER_NONE   # 아직 멂
  assert dh._k9_blinker_side(_cs(v=14.0), _cm("turn right", 55.0), True) == BLINKER_RIGHT   # 4초 거리(56m) 안
  assert dh._k9_blinker_side(_cs(v=0.0), _cm("turn right", 30.0), True) == BLINKER_RIGHT    # 빨간불 정차(로그: 20~34m)
  out = [dh._k9_blinker_side(_cs(v=0.0), _cm("turn right prepare", 30.0), True) for _ in range(14)]
  assert out[-1] == BLINKER_NONE   # 준비 안내는 지시 아님 → 0.5초 뒤 끝
  dh = _dh()
  assert dh._k9_blinker_side(_cs(v=3.0), _cm("turn left", 20.0), True) == BLINKER_LEFT
  assert dh._k9_blinker_side(_cs(v=4.0, angle=120.0), _cm("turn left", -5.0), True) == BLINKER_LEFT
  # 내비가 먼저 다음 안내(직진·반대쪽 회전)로 넘어가도 핸들이 풀릴 때까지 유지
  assert dh._k9_blinker_side(_cs(v=5.0, angle=90.0), _cm("none", 300.0), True) == BLINKER_LEFT
  assert dh._k9_blinker_side(_cs(v=5.0, angle=60.0), _cm("turn right", 30.0), True) == BLINKER_LEFT
  assert dh._k9_blinker_side(_cs(v=6.0, angle=20.0), _cm("none", 300.0), True) == BLINKER_NONE
  assert dh._k9_blinker_side(_cs(v=6.0, angle=5.0), _cm("none", 300.0), True) == BLINKER_NONE
  # 회전 지점을 지난 뒤 핸들이 풀려 꺼졌으면, 안내가 아직 남아 있어도 다시 켜지 않음(로그 재생에서 깜빡임 발견)
  dh = _dh()
  assert dh._k9_blinker_side(_cs(v=3.0), _cm("turn right", 20.0), True) == BLINKER_RIGHT
  assert dh._k9_blinker_side(_cs(v=4.0, angle=-90.0), _cm("turn right", -5.0), True) == BLINKER_RIGHT
  assert dh._k9_blinker_side(_cs(v=5.0, angle=-20.0), _cm("turn right", -13.0), True) == BLINKER_NONE
  assert dh._k9_blinker_side(_cs(v=5.0, angle=-18.0), _cm("turn right", -13.0), True) == BLINKER_NONE
  # 돌지 않고 안내가 사라지면 0.5초 뒤 끔(거리 값이 한 번 튀는 것으로는 안 꺼짐)
  dh = _dh()
  assert dh._k9_blinker_side(_cs(), _cm("atc left", 30.0), True) == BLINKER_LEFT
  assert dh._k9_blinker_side(_cs(), _cm("atc left", 300.0), True) == BLINKER_LEFT
  assert dh._k9_blinker_side(_cs(), _cm("atc left", 30.0), True) == BLINKER_LEFT
  out = [dh._k9_blinker_side(_cs(), _cm("none", 0.0), True) for _ in range(14)]
  assert out[0] == BLINKER_LEFT and out[-1] == BLINKER_NONE
  # 경로 안내가 끊겼거나, 진욱님이 경로 지시를 물린 뒤에는 새로 켜지 않음
  dh = _dh()
  assert dh._k9_blinker_side(_cs(), _cm("turn left", 20.0), True, False) == BLINKER_NONE
  dh.atc_active = 2
  assert dh._k9_blinker_side(_cs(), _cm("turn left", 20.0), True, True) == BLINKER_NONE
  dh.atc_active, dh.blinker_ignore = 1, True
  assert dh._k9_blinker_side(_cs(), _cm("fork right", 50.0), True, True) == BLINKER_NONE
  # 핸들이 계속 꺾인 채 안내가 끝난 지 15초가 넘으면 끔(끝없이 켜 두지 않음)
  dh = _dh()
  dh._k9_blinker_side(_cs(angle=-100.0), _cm("turn right", 5.0), True)
  for _ in range(int(15.0 / DT_MDL) - 2):
    assert dh._k9_blinker_side(_cs(angle=-100.0), _cm("none", 0.0), True) == BLINKER_RIGHT
  for _ in range(4):
    dh._k9_blinker_side(_cs(angle=-100.0), _cm("none", 0.0), True)
  assert dh._k9_blinker_side(_cs(angle=-100.0), _cm("none", 0.0), True) == BLINKER_NONE
  # 운전자가 반대쪽을 켜면 안 켬
  dh = _dh()
  assert dh._k9_blinker_side(_cs(left=True), _cm("turn right", 20.0), True) == BLINKER_NONE
  # 회전 지점을 지나 직진해 버렸는데 안내가 남아 있으면 8초 뒤 끔(교차검증 12-22)
  dh = _dh()
  assert dh._k9_blinker_side(_cs(), _cm("turn left", 10.0), True) == BLINKER_LEFT
  out = [dh._k9_blinker_side(_cs(), _cm("turn left", -10.0), True) for _ in range(int(9.0 / DT_MDL))]
  assert out[int(7.0 / DT_MDL)] == BLINKER_LEFT and out[-1] == BLINKER_NONE


def test_fork_near_the_split_only():
  dh = _dh()
  assert dh._k9_blinker_side(_cs(v=27.8), _cm("fork right", 300.0), True) == BLINKER_NONE
  assert dh._k9_blinker_side(_cs(v=27.8), _cm("fork right", 110.0), True) == BLINKER_RIGHT
  assert dh._k9_blinker_side(_cs(v=27.8), _cm("fork right prepare", 110.0), True) == BLINKER_NONE
  assert dh._k9_blinker_side(_cs(v=27.8), _cm("fork left", 50.0), True) == BLINKER_LEFT
  assert dh._k9_blinker_side(_cs(v=27.8), _cm("fork left", -3.0), True) == BLINKER_NONE


def test_controlsd_uses_only_the_mark():
  cc = NS(leftBlinker=True, rightBlinker=True)
  set_k9_blinkers(cc, NS(desireLog="x |K9OT:1 |K9BL:R |K9XM:a"), True)
  assert (cc.leftBlinker, cc.rightBlinker) == (False, True)
  set_k9_blinkers(cc, NS(desireLog="x |K9BL:L"), True)
  assert (cc.leftBlinker, cc.rightBlinker) == (True, False)
  set_k9_blinkers(cc, NS(desireLog="x |K9BL:L"), False)        # 모델 신호가 끊기면 끔
  assert (cc.leftBlinker, cc.rightBlinker) == (False, False)
  cc = NS(leftBlinker=True, rightBlinker=False)                # 운전자 깜빡이로 대기 중인 상태(표시 없음)는 요청 아님
  set_k9_blinkers(cc, NS(desireLog="x"), True)
  assert (cc.leftBlinker, cc.rightBlinker) == (False, False)


# ---- 깜빡이만으로는 차로를 바꾸지 않음(K9BlinkerNoLaneChange): 차선변경 판단 전체를 돌려 확인 ----
def _fsm(nochange=1, blinker=None, on=(20, 200), torque=0.0, torque_on=(60, 70), atc="none", cmd_at=None, autobl=0, lamp=None, n=260, **side_kw):
  h = DesireHelper()
  h._update_params_periodic = lambda: None
  h._process_sides = lambda *a: None
  h._check_desire_state = lambda *a: None
  h._k9_noo_observe = lambda *a: None
  h.laneChangeNeedTorque, h.laneChangeBsd = side_kw.pop("need_torque", 0), 0
  h.laneLineCheck = side_kw.pop("llc", 0)
  h.k9BlinkerNoChange, h.k9AutoBlinker = nochange, autobl
  starts, prev = [], LaneChangeState.off
  for i in range(n):
    for s in (h.left, h.right):
      s.lane_available = s.lane_change_available_geom = s.lane_change_available = True
      s.edge_available = s.side_object_detected = False
      s.dist_to_edge_far, s.bsd_hold_counter, s.lane_line_info_mod = 2.0, 0, 0
      s.lane_line_info_edge_detect = s.lane_change_available_released = s.lane_available_trigger = s.lane_appeared = False
      s.lane_exist_count.counter = 40
      for k, val in side_kw.items():
        setattr(s, k, val(i) if callable(val) else val)
    h.k9_live_tracks = NS(points=[])
    lit = blinker is not None and on[0] <= i < on[1]
    lamp_l, lamp_r = lamp(i, h) if lamp else (lit and blinker == "left", lit and blinker == "right")
    push = torque if torque_on[0] <= i < torque_on[1] else 0.0
    cs = NS(canValid=True, leftBlinker=lamp_l, rightBlinker=lamp_r, vEgo=20.0, aEgo=0.0, trailerConnected=False, cruiseCancelState=False,
            steeringTorque=push, steeringPressed=push != 0.0, steeringAngleDeg=0.0, leftBlindspot=False, rightBlindspot=False,
            latEnabled=True, gearShifter='drive', steerFaultTemporary=False, steerFaultPermanent=False)
    idx = 1 if cmd_at is not None and i >= cmd_at else 0
    cm = NS(atcType=atc, carrotCmdIndex=idx, carrotCmd="LANECHANGE" if idx else "", carrotArg="LEFT", xDistToTurn=300, nRoadLimitSpeed=30, xTurnInfo=0)
    h.update(cs, NS(), True, 0.0, cm, NS(leadsLeft=[], leadsRight=[]))
    if h.lane_change_state == LaneChangeState.laneChangeStarting and prev != LaneChangeState.laneChangeStarting:
      starts.append(i)
    prev = h.lane_change_state
  return starts


def test_blinker_alone_no_longer_changes_lanes():
  assert _fsm(0, "left")                                   # 원래: 깜빡이만으로 옮김
  assert _fsm(1, "left") == [] and _fsm(1, "right") == []
  assert _fsm(1, "left", lane_line_info_edge_detect=True) == []
  assert _fsm(1, "left", lane_change_available_released=lambda i: i > 60) == []
  assert _fsm(1, "left", llc=2, lane_change_available_geom=False, lane_change_available=False) == []
  assert _fsm(1, "left", need_torque=1) == []
  assert len(_fsm(1, "left", torque=1.0)) == 1             # 깜빡이 + 그쪽으로 핸들
  assert len(_fsm(1, "right", torque=-1.0)) == 1
  assert _fsm(1, "left", torque=-1.0) == []                # 반대쪽으로 밀면 안 옮김


def test_same_side_blinker_does_not_change_automatic_moves():
  base = _fsm(1, None, cmd_at=60)
  assert len(base) == 1
  same = _fsm(1, "left", cmd_at=60)                        # 같은 쪽 깜빡이: 깜빡이 없을 때와 같은 때 시작(대기 상태가 미리 돼 있어 1주기 차이)
  assert len(same) == 1 and abs(same[0] - base[0]) <= 1
  assert _fsm(1, "right", cmd_at=60) == []                 # 반대쪽 깜빡이: 안 옮김
  a, b = _fsm(1, "right", atc="fork right"), _fsm(1, None, atc="fork right")
  assert len(a) == len(b) and all(abs(x - y) <= 1 for x, y in zip(a, b))


def test_own_lamp_seen_as_blinker_cannot_chain_lane_changes():
  """차가 켠 등이 운전자 깜빡이처럼 보이더라도(가림이 실패한 최악의 경우) 깜빡이만으로는 다음 차로로 넘어가지 않음."""
  st = {"last": None}

  def lamp(i, h):
    if "K9BL:L" in h.desireLog:
      st["last"] = i
    return (st["last"] is not None and i - st["last"] <= 110), False
  assert len(_fsm(1, None, cmd_at=60, autobl=1, lamp=lamp, n=500)) == 1
