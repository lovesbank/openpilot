"""K9(12-26 진욱님): 시내 회전 1500m 앞부터 최소 차선변경 차로를 노란색으로."""
from types import SimpleNamespace as NS

import pytest

from openpilot.selfdrive.carrot.k9_lane_guide import LaneGuide, pick

L, S, R, SR = 2, 8, 32, 40


def P(d, turn, avail, etc=None):
  return (float(d), turn, avail, etc or [0] * len(turn))


def test_his_example_left_turn_after_two_crossings():
  """3차로, 교차로 둘을 지나 좌회전. 모두 직진되는 동안은 1차로."""
  pics = [P(400, [S, S, S], [S, S, S]), P(800, [S, S, SR], [S, S, S]), P(1200, [L, S, S], [L, 0, 0])]
  assert pick(pics, 1200, True) == 0


def test_left_only_lane_on_the_way_is_avoided_then_taken():
  pics = [P(400, [L, S, SR], [0, S, S]), P(1000, [L, S, SR], [L, 0, 0])]
  assert pick(pics, 1000, True) == 1              # 좌회전 전용 1차로로 가면 직진을 못 함
  assert pick([P(600, *pics[1][1:])], 600, True) == 0           # 지난 뒤에는 1차로


def test_right_only_lane_on_the_way_is_avoided_then_taken():
  pics = [P(300, [S, S, R], [S, S, 0]), P(900, [L, S, SR], [0, 0, R])]
  assert pick(pics, 900, False) == 1
  assert pick([P(600, *pics[1][1:])], 600, False) == 2


def test_fewer_lanes_later():
  """3차로가 2차로로 줄어도 좌회전 쪽으로 이어지는 차로."""
  pics = [P(300, [S, S, S], [S, S, S]), P(700, [S, S], [S, S]), P(1100, [L, S], [L, 0])]
  assert pick(pics, 1100, True) == 0
  pics = [P(300, [S, S, S], [S, S, S]), P(700, [S, SR], [S, S]), P(1100, [S, R], [0, R])]
  assert pick(pics, 1100, False) == 2


def test_leftmost_lane_that_turns_away_later_is_not_chosen():
  """네 차로가 모두 녹색이어도 1차로가 다음에 좌회전 전용이 되면 2차로(우회전하러 가는 길에서는 맨 오른쪽)."""
  pics = [P(200, [S, S, S, S], [S, S, S, S]), P(600, [L, S, S, SR], [0, S, S, S]), P(1000, [L, S, S, SR], [L, 0, 0, 0])]
  assert pick(pics, 1000, True) in (0, 1)
  pics = [P(200, [S, S, S, S], [S, S, S, S]), P(600, [S, S, S, R], [S, S, S, 0]), P(1000, [S, S, S, R], [0, 0, 0, R])]
  assert pick(pics, 1000, False) == 2             # 맨 오른쪽은 다음 교차로에서 우회전 전용


def test_two_turn_lanes_pick_the_nearer_one():
  pics = [P(300, [L, S, S], [0, S, S]), P(700, [L, L, S, S], [L, L, 0, 0])]
  assert pick(pics, 700, True) == 1


def test_bus_lane_is_never_yellow():
  assert pick([P(300, [S, S, SR], [S, S, S], [0, 0, 0x40]), P(800, [S, S, SR], [0, 0, R])], 800, False) == 1


def test_real_log_20a_right_turn():
  pics = [P(642, [2, 8, 8, 8, 32], [0, 8, 8, 8, 0]), P(874, [3, 8, 8, 40], [0, 8, 8, 8]), P(983, [8, 8, 8, 40], [8, 8, 8, 8]), P(1200, [2, 2, 8, 8, 8, 32], [0, 0, 8, 8, 8, 0])]
  assert pick(pics, 1492, False) == 3             # 회전 그림이 아직 안 왔어도 직진되는 차로 가운데 맨 오른쪽


def test_real_log_208_left_turn():
  pics = [P(393, [7, 8, 8, 40], [0, 8, 8, 8]), P(568, [8, 8, 40], [8, 8, 8]), P(786, [3, 2, 8, 8, 8, 40], [0, 0, 8, 8, 8, 0]), P(1081, [3, 8, 8, 40], [2, 0, 0, 0])]
  assert pick(pics, 1082, True) == 1


@pytest.mark.parametrize('pics,d,left', [
  ([], 500, True),
  ([P(500, [L, S], [L, 0])], 1600, True),                 # 1500m 밖
  ([P(500, [L, S], [0, 0])], 500, True),                  # 갈 수 있는 차로 없음
  ([P(500, [L, S], [0, S])], 500, True),                  # 회전 그림이 좌회전 안내와 다름
])
def test_unknown_shows_nothing(pics, d, left):
  assert pick(pics, d, left) is None


def _lane(d, turn, avail, visible=True):
  return NS(meta=NS(present=True, receivedMonoTimeNanos=0), count=len(turn), distanceM=d, visible=visible, turnInfo=turn, available=avail, etcInfo=[0] * len(turn))


def _navi(cur, ahead):
  return NS(laneCurrent=cur, laneAhead=ahead)


def test_guide_follows_the_picture_on_screen_and_does_not_flicker():
  a, b = _lane(400, [L, S, SR], [0, S, S]), _lane(1000, [L, S, SR], [L, 0, 0])
  g = LaneGuide()
  pic, lane = g.update(_navi(a, [a, b]), 1, 1000, 0.0, 0)
  assert pic[1] == [L, S, SR] and pic[2] == [0, S, S] and lane == 1
  assert g.update(_navi(a, [a]), 1, 1000, 0.0, 0)[1] == 1            # 한 번 빠진 그림에 흔들리지 않음
  assert g.update(_navi(b, [b]), 1, 1000, 0.0, 0)[1] == 0


@pytest.mark.parametrize('info', [0, 3, 4, 6])
def test_only_city_left_and_right_turns(info):
  a = _lane(400, [S, S], [S, S])
  assert LaneGuide().update(_navi(a, [a]), info, 400, 0.0, 0) == (None, None)


def test_first_picture_is_used_when_the_current_one_is_hidden():
  hidden = _lane(0, [], [], visible=False)
  pic, lane = LaneGuide().update(_navi(hidden, [_lane(700, [S, S], [S, S]), _lane(1200, [L, S], [L, 0])]), 1, 1200, 0.0, 0)
  assert pic[0] == 700 and lane == 0


def test_only_lanes_that_turn_count_at_the_turn():
  assert pick([P(300, [S, SR, S], [S, R, S])], 300, False) == 1


def test_red_light_wait_does_not_skip_the_crossing_in_between():
  """교차검증(12-26): 신호에 60초 서 있다 움직이면 그 시간이 거리로 바뀌어 중간 교차로를 건너뛰고 우회전 전용 차로를 칠하던 것."""
  g, rx = LaneGuide(), 10 ** 9
  mid, turn = _lane(100, [S, S, R], [S, S, 0]), _lane(400, [L, S, SR], [0, 0, R])
  for x in (mid, turn):
    x.meta.receivedMonoTimeNanos = rx
  now = rx
  for i in range(700):
    now += 10 ** 8
    pic, lane = g.update(_navi(mid, [mid, turn]), 2, 400, 0.0 if i < 600 else 1.0, now)
    assert lane == 1 and pic[1] == [S, S, R]
  assert 88.0 < pic[0] < 92.0


def test_driving_shortens_the_distance_between_messages():
  g, rx = LaneGuide(), 10 ** 9
  mid, turn = _lane(100, [S, S, R], [S, S, 0]), _lane(400, [L, S, SR], [0, 0, R])
  for x in (mid, turn):
    x.meta.receivedMonoTimeNanos = rx
  for i in range(120):
    pic, lane = g.update(_navi(_lane(0, [], [], False), [mid, turn]), 2, 400 - i, 10.0, rx + i * 10 ** 8)
  assert pic[1] == [L, S, SR] and lane == 2


def test_blinking_current_picture_does_not_alternate():
  a, b = _lane(100, [S, S, R], [S, S, 0]), _lane(400, [L, S, SR], [0, S, S])
  g, seen = LaneGuide(), []
  for i in range(60):
    cur = b if i % 2 == 0 else _lane(0, [], [], False)
    pic, _ = g.update(_navi(cur, [a, b, _lane(800, [S, SR], [0, R])]), 2, 800, 0.0, (i + 10) * 10 ** 8)
    seen.append(tuple(pic[1]))
  assert len(set(seen)) == 1
