"""K9(2027-01-01): 분기 안내가 켜지는 순간 시속 30 아래였어도, 안내가 살아 있는 동안 속도가 오르면 차로 변경 준비를 시작한다.
근거: 주행 00000212의 10:14·10:47 우측 분기. 안내가 199m 앞에서 켜질 때 시속 29~29.9 → 그 뒤 31~37로 달려도 끝까지 시작 안 함."""
from types import SimpleNamespace as NS

import pytest

from openpilot.cereal import car, log
from openpilot.selfdrive.controls.lib.desire_helper import DesireHelper

LCS = log.LaneChangeState
KPH = 1 / 3.6


@pytest.fixture
def drive(monkeypatch):
  monkeypatch.setattr('openpilot.selfdrive.controls.lib.desire_helper.Params', lambda: NS())
  monkeypatch.setattr('openpilot.selfdrive.controls.lib.desire_helper.CommandReader', lambda *a, **kw: NS(read=lambda **kw: None))
  monkeypatch.setattr('openpilot.selfdrive.controls.lib.desire_helper.read_json', lambda *a: {})
  helper = DesireHelper()
  helper.k9ExitOnly = False
  helper._update_params_periodic = lambda: None
  helper._check_desire_state = lambda *args: None
  cs = car.CarState.new_message(
    canValid=True, gearShifter='drive', vEgo=29.5 * KPH, tbtRearInputsAvailable=True, tbtRightRearBlocked=False, leftLaneLine=11, rightLaneLine=21
  )
  md = log.ModelDataV2.new_message()
  md.laneLines = [{'x': list(range(33)), 'y': [y] * 33} for y in (-5.4, -1.8, 1.8, 5.4)]
  md.roadEdges = [{'x': list(range(33)), 'y': [y] * 33} for y in (-8.0, 8.0)]
  md.laneLineProbs = [1.0] * 4
  md.meta.desireState = [0.0] * 8
  radar = log.RadarState.new_message()
  nav = NS(atcType='', carrotCmdIndex=0, carrotCmd='', carrotArg='')
  state = NS(h=helper, cs=cs, md=md, radar=radar, nav=nav, now=10.0)

  def step(n=1, kph=None):
    if kph is not None:
      cs.vEgo = kph * KPH
    for _ in range(n):
      state.now += 0.05
      cs.laneLineInfoMonoTime = int((state.now - 0.01) * 1e9)
      helper.update(cs, md, True, 0.5, nav, radar, atc_valid=True)
    return helper.lane_change_state

  monkeypatch.setattr('openpilot.selfdrive.controls.lib.desire_helper.time.monotonic', lambda: state.now)
  state.step = step
  step(30)
  yield state


def test_fork_cue_below_30_then_faster_starts_prepare(drive):
  drive.nav.atcType = 'fork right'
  assert drive.step(20) == LCS.off                   # 시속 29.5: 시작 안 함(전과 같음)
  assert drive.step(20, kph=31.0) == LCS.off         # 30을 막 넘은 정도로는 아직(32부터: 30 근처에서 켜졌다 꺼졌다 하지 않게)
  assert drive.step(5, kph=33.0) == LCS.preLaneChange


def test_no_late_start_after_cue_gone_or_canceled(drive):
  drive.nav.atcType = 'fork right'
  drive.step(20)
  drive.nav.atcType = 'fork right canceled'
  assert drive.step(20, kph=36.0) == LCS.off
  drive.nav.atcType = ''
  assert drive.step(20, kph=36.0) == LCS.off


def test_speed_dip_during_prepare_then_recover(drive):
  drive.nav.atcType = 'fork right'
  drive.step(20)
  assert drive.step(5, kph=33.0) == LCS.preLaneChange
  assert drive.step(5, kph=29.0) == LCS.off          # 30 아래로 떨어지면 준비를 거둠(전과 같음)
  assert drive.step(5, kph=31.0) == LCS.off
  assert drive.step(5, kph=33.0) == LCS.preLaneChange  # 안내가 살아 있으면 다시


def test_normal_start_at_speed_unchanged(drive):
  drive.step(5, kph=72.0)
  drive.nav.atcType = 'fork right'
  assert drive.step(3) == LCS.preLaneChange


def test_countersteer_cancel_is_not_revived(drive):
  # 교차검증: 준비 중 반대로(왼쪽으로) 밀어 거둔 안내는, 속도가 30 아래로 갔다 다시 올라도 그 안내가 끝날 때까지 다시 준비하지 않음
  drive.nav.atcType = 'fork right'
  drive.step(20)
  assert drive.step(5, kph=33.0) == LCS.preLaneChange
  drive.cs.steeringPressed, drive.cs.steeringTorque = True, 200.0
  assert drive.step(3) == LCS.off
  drive.cs.steeringPressed, drive.cs.steeringTorque = False, 0.0
  drive.step(10, kph=28.0)
  assert drive.step(20, kph=36.0) == LCS.off
  drive.nav.atcType = ''
  drive.step(5)
  drive.nav.atcType = 'fork right'                   # 새 안내는 평소대로
  assert drive.step(3) == LCS.preLaneChange


def test_old_cue_mark_does_not_start_other_side(drive):
  # 교차검증: 30 아래에서 'fork right'로 생긴 표시가, 안내가 다른 쪽으로 바뀐 뒤의 시작에 쓰이지 않음
  drive.nav.atcType = 'fork right'
  drive.step(20)
  assert drive.h._k9_atc_late
  drive.nav.atcType = 'fork right canceled'
  drive.step(2)
  assert not drive.h._k9_atc_late


def test_no_late_start_after_fork_point(drive):
  drive.nav.atcType = 'fork right'
  drive.nav.xDistToTurn = 120
  drive.step(20)
  drive.nav.xDistToTurn = -3
  assert drive.step(10, kph=36.0) == LCS.off
