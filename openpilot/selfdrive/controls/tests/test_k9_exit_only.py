"""K9(12-26 진욱님): 스스로 하는 차로 변경은 '맨 오른쪽 차로에서 나가는 차로가 열리면 들어가기'뿐. 나머지는 깜빡이로 직접."""
from types import SimpleNamespace as NS

import pytest

from openpilot.cereal import car, log
from openpilot.selfdrive.controls.lib import desire_helper as dh

S = log.LaneChangeState
SHUT, LANE = 1.8, 5.4          # 차 가운데~도로 끝: 갓길뿐 / 옆에 한 차로


@pytest.fixture
def drive(monkeypatch):
  monkeypatch.setattr(dh, 'Params', lambda: NS(get_int=lambda k: 4, get_bool=lambda k: False, get_float=lambda k: 0.0, get=lambda k, *a, **kw: None))
  monkeypatch.setattr(dh, 'CommandReader', lambda *a, **kw: NS(read=lambda **kw: None))
  monkeypatch.setattr(dh, 'read_json', lambda *a: {})
  h = dh.DesireHelper()
  h._update_params_periodic = lambda: None
  h._check_desire_state = lambda *a: None
  h._k9_exit_only()
  h.k9ExitEarly, h.k9ForkLateCut, h.laneLineCheck, h.laneChangeNeedTorque = 3, 40, 2, 0
  cs = car.CarState.new_message(canValid=True, gearShifter='drive', vEgo=20.0, tbtRearInputsAvailable=True, tbtRightRearBlocked=False, leftLaneLine=11, rightLaneLine=11)
  md = log.ModelDataV2.new_message()
  md.meta.desireState = [0.0] * 8
  radar = log.RadarState.new_message()
  nav = NS(atcType='none', xDistToTurn=900.0, carrotCmdIndex=0, carrotCmd='', carrotArg='', nRoadLimitSpeed=80)
  st = NS(h=h, cs=cs, nav=nav, radar=radar, now=10.0, speed=0.0)

  def road(right_edge, left=True, right_lane=False):
    md.laneLines = [{'x': list(range(33)), 'y': [y] * 33} for y in (-5.4, -1.8, 1.8, 5.4)]
    md.roadEdges = [{'x': list(range(33)), 'y': [y] * 33} for y in (-8.0 if left else -2.2, right_edge)]
    md.laneLineProbs = [1.0 if left else 0.0, 1.0, 1.0, 1.0 if right_lane else 0.0]
    md.roadEdgeStds = [0.3, 0.3]

  def step(n, prob=0.5):
    out = []
    for _ in range(n):
      st.now += 0.05
      nav.xDistToTurn -= st.speed * 0.05
      cs.laneLineInfoMonoTime = int((st.now - 0.01) * 1e9)
      h.update(cs, md, True, prob, nav, radar, atc_valid=True)
      out.append((h.lane_change_state, h.lane_change_direction, h.desire))
    return out
  monkeypatch.setattr(dh.time, 'monotonic', lambda: st.now)
  st.road, st.step = road, step
  road(2.6)
  step(60)
  yield st


def _started(out):
  return any(x[0] == S.laneChangeStarting for x in out)


def _fork(d, dist=440.0, kind='fork right'):
  d.nav.atcType, d.nav.xDistToTurn = kind, dist
  return d.step(40)


def _enter(d, dist=200.0):
  d.nav.xDistToTurn = dist
  d.road(5.2)
  return _started(d.step(40))


def test_enters_the_exit_from_the_last_lane_without_blinker(drive):
  assert not _started(_fork(drive))
  assert drive.h._k9_exit_last
  drive.nav.xDistToTurn = 200.0
  drive.road(5.2)                       # 나가는 차로가 열림, 선은 실선(11)으로 읽힘
  assert _started(drive.step(30))


def test_gas_and_no_cruise_do_not_matter(drive):
  drive.cs.gasPressed = True
  drive.cs.cruiseState.enabled = False
  _fork(drive)
  drive.nav.xDistToTurn = 200.0
  drive.road(5.2)
  assert _started(drive.step(30))


def test_only_once_per_fork(drive):
  _fork(drive)
  drive.nav.xDistToTurn = 240.0
  drive.road(5.2)
  assert _started(drive.step(30))
  drive.step(60, prob=0.0)              # 다 옮김
  drive.road(2.6)
  drive.step(60, prob=0.0)
  drive.nav.xDistToTurn = 200.0
  drive.road(5.2)
  assert not _started(drive.step(60, prob=0.0))
  drive.nav.atcType = 'none'
  drive.step(5)
  assert not drive.h._k9_exit_used and not drive.h._k9_exit_last


def test_not_in_the_last_lane_means_no_move_and_no_pull(drive):
  drive.road(8.0, right_lane=True)
  drive.step(60)
  drive.cs.rightLaneLine = 10           # 점선이어도
  out = _fork(drive) + drive.step(60)
  drive.nav.xDistToTurn = 200.0
  out += drive.step(60)
  assert all(x[0] == S.off and x[2] == log.Desire.none for x in out)     # 오른쪽으로 끄는 지시도 없음


@pytest.mark.parametrize('kind', ['fork left', 'atc left', 'atc right'])
@pytest.mark.parametrize('torque', [0.0, 1.0, -1.0])
def test_other_route_moves_are_gone(drive, kind, torque):
  drive.road(8.0, right_lane=True)
  drive.cs.leftLaneLine = drive.cs.rightLaneLine = 10
  drive.step(60)
  drive.cs.steeringTorque, drive.cs.steeringPressed = torque, torque != 0
  out = _fork(drive, 300.0, kind) + drive.step(100)
  assert all(x[0] == S.off for x in out)


@pytest.mark.parametrize('kind', ['none', 'fork right', 'fork left', 'atc left', 'atc right', 'fork right prepare'])
@pytest.mark.parametrize('left', [True, False])
def test_driver_blinker_changes_lane_on_every_route(drive, kind, left):
  drive.road(8.0, right_lane=True)
  drive.cs.leftLaneLine = drive.cs.rightLaneLine = 10
  drive.step(60)
  _fork(drive, 400.0, kind)
  drive.cs.leftBlinker, drive.cs.rightBlinker = left, not left
  out = drive.step(20)
  assert _started(out)
  assert drive.h.lane_change_direction == (log.LaneChangeDirection.left if left else log.LaneChangeDirection.right)


def test_blinker_still_waits_for_a_car_beside(drive):
  drive.road(8.0, right_lane=True)
  drive.cs.rightLaneLine = 10
  drive.cs.rightBlindspot = True
  drive.step(60)
  drive.cs.rightBlinker = True
  assert not _started(drive.step(40))


def test_exit_waits_for_a_car_then_goes(drive):
  _fork(drive)
  drive.cs.rightBlindspot = True
  drive.nav.xDistToTurn = 240.0
  drive.road(5.2)
  assert not _started(drive.step(100))
  drive.cs.rightBlindspot = False
  assert _started(drive.step(60))


def test_push_back_ends_it_for_this_fork(drive):
  """07:32 여수: 한 번 막았는데 14초 뒤 또 옮기려 했음."""
  _fork(drive)
  drive.nav.xDistToTurn = 240.0
  drive.road(5.2)
  assert _started(drive.step(30))
  drive.cs.steeringTorque, drive.cs.steeringPressed = 1.0, True
  assert drive.step(5)[-1][0] == S.off
  drive.cs.steeringTorque, drive.cs.steeringPressed = 0.0, False
  assert not _started(drive.step(300))


def test_left_blinker_opts_out_of_the_right_exit(drive):
  _fork(drive)
  drive.cs.leftBlinker = True
  drive.cs.leftBlindspot = True         # 왼쪽도 아직 못 옮김
  drive.step(10)
  drive.cs.leftBlinker = drive.cs.leftBlindspot = False
  drive.step(10)
  drive.nav.xDistToTurn = 200.0
  drive.road(5.2)
  assert not _started(drive.step(60))


def test_everything_else_is_forced_off_whatever_is_stored(drive):
  h = drive.h
  assert not any((h.k9NooMode, h.k9LeadAvoidMode, h.k9MergeMode, h.k9MergeYieldMode, h.k9CityLanePrep, h.k9AtcLeftAuto, h.k9ExitHugMode,
                  h.k9CenterPassMode, h.k9PassLaneMin, h.k9OvertakeLever, h.k9OvertakeFast, h.k9BlinkerNoChange))


def test_params_path_calls_it(monkeypatch):
  class P:
    def get_int(self, k): return 0 if k in ("K9AutoBlinker",) else 2
    def get_bool(self, k): return False
    def get_float(self, k): return 0.0
    def get(self, k, *a, **kw): return None
  h = dh.DesireHelper()
  h.params, h.frame = P(), 0
  h._update_params_periodic()
  assert h.k9NooMode == h.k9LeadAvoidMode == h.k9CenterPassMode == h.k9BlinkerNoChange == 0 and h.k9BlinkerChange == 1


@pytest.mark.parametrize('kind', ['fork right', 'fork left', 'atc left', 'atc right', 'none'])
@pytest.mark.parametrize('line', [11, 21])
@pytest.mark.parametrize('left', [True, False])
def test_blinker_alone_never_crosses_a_solid_line(drive, kind, line, left):
  """교차검증(12-26): 경로 안내가 있을 때 깜빡이만 켜도 중앙선·실선을 넘던 것."""
  drive.road(8.0, right_lane=True)
  drive.cs.leftLaneLine = drive.cs.rightLaneLine = line
  drive.nav.nRoadLimitSpeed = 100       # 시내 실선 규칙(K9CitySolidCross)이 아닌 길
  drive.step(60)
  _fork(drive, 190.0, kind)
  drive.cs.leftBlinker, drive.cs.rightBlinker = left, not left
  assert not _started(drive.step(80))


def test_blinker_with_an_open_exit_still_enters(drive):
  _fork(drive)
  drive.cs.rightBlinker = True
  assert _enter(drive)


def test_next_fork_right_after_the_first(drive):
  _fork(drive)
  assert _enter(drive)
  drive.step(60, prob=0.0)
  drive.road(2.6)
  drive.step(60, prob=0.0)
  drive.nav.xDistToTurn = 20.0
  drive.step(5, prob=0.0)
  drive.nav.atcType, drive.nav.xDistToTurn = 'fork right prepare', 1200.0
  drive.step(20, prob=0.0)
  _fork(drive)
  assert _enter(drive)


def test_left_then_right_blinker_brings_the_exit_back(drive):
  _fork(drive)
  drive.cs.leftBlindspot = True
  drive.cs.leftBlinker = True
  drive.step(10)
  drive.cs.leftBlinker = False
  drive.step(5)
  drive.cs.rightBlinker = True
  drive.step(10)
  drive.cs.rightBlinker = False
  drive.step(5)
  assert _enter(drive)


def test_lost_outer_line_does_not_make_a_middle_lane_the_last(drive):
  drive.road(8.6)                       # 바깥 선만 안 보임, 도로 끝은 두 차로 밖
  drive.nav.atcType, drive.nav.xDistToTurn = 'fork right prepare', 750.0
  drive.step(60)
  assert not drive.h._k9_exit_last
  drive.cs.rightLaneLine = 10
  drive.road(8.0, right_lane=True)
  assert not _started(_fork(drive) + drive.step(60))


def test_last_lane_far_away_does_not_count(drive):
  drive.nav.atcType, drive.nav.xDistToTurn = 'fork right prepare', 2900.0
  drive.step(60)
  drive.road(8.0, right_lane=True)
  drive.cs.rightLaneLine = 10
  drive.step(40)
  assert not _started(_fork(drive) + drive.step(60))


def test_dashed_exit_line(drive):
  _fork(drive)
  drive.cs.rightLaneLine = 10
  assert _enter(drive)


@pytest.mark.parametrize('glitch', [0.0, 420.0])
def test_distance_glitch_does_not_allow_a_second_start(drive, glitch):
  _fork(drive)
  assert _enter(drive, 240.0)
  drive.step(60, prob=0.0)
  drive.road(2.6)
  drive.step(60, prob=0.0)
  drive.nav.xDistToTurn = glitch
  drive.step(2, prob=0.0)
  drive.nav.xDistToTurn = 200.0
  drive.step(30, prob=0.0)
  drive.road(5.2)
  assert drive.h._k9_exit_used and not _started(drive.step(60, prob=0.0))
