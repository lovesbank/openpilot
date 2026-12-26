"""K9 시내 회전 노란 차로(12-26 진욱님). 외부 의존성 없음. 화면 표시만 하고 차는 움직이지 않음.

"1500미터 전부터 … 최종 교차로에서 좌회전하기까지 최소 차선변경으로 가는 차로는 노란색으로 … 차로 줄어든 거까지 계산해서 …
우회전 전용차로로 미리 가 버리면 직진을 못 하니 그것까지 계산", "고속도로는 녹색 그대로".

티맵은 앞 교차로 4개까지 차로 그림(carrotNavi.laneAhead: 차로마다 화살표와 갈 수 있는 화살표)을 보낸다.
회전할 교차로부터 거꾸로, 갈 수 있는 차로마다 '여기로 지나가면 앞으로 차로를 몇 번 바꿔야 하나'를 세고 가장 적은 차로를 고른다.
교차로를 지나 차로 수가 달라질 때 왼쪽이 이어지는지 오른쪽이 이어지는지는 티맵이 알려 주지 않으므로, 양쪽 끝 경우 가운데 나쁜 쪽으로 센다."""

SHOW_M = 1500.0
SAME_M = 60.0            # 그림 거리와 회전 거리가 이 안이면 회전할 교차로의 그림
LEFT_BITS, STRAIGHT, RIGHT_BITS = 0x07, 0x08, 0x30     # 유턴·좌회전·왼쪽 방향 / 직진 / 오른쪽 방향·우회전
BUS, RECOMMEND = 0x40, 0x80


def _ok(pic, i):
  """i번째(왼쪽부터 0) 차로로 내 경로를 갈 수 있는지."""
  _, turn, avail, etc = pic
  a = int(avail[i]) if i < len(avail) else 0
  t = int(turn[i]) if i < len(turn) else 0
  e = int(etc[i]) if i < len(etc) else 0
  return 0 < a <= 0x3f and not a & ~t and not e & BUS


def _count(pic):
  return len(pic[1])


def _entries(prev, j, nxt):
  """앞 교차로를 j번 차로로 지나면 다음 교차로 그림의 몇 번 차로에 있게 되나(있을 수 있는 가장 왼쪽과 가장 오른쪽)."""
  through = [i for i in range(_count(prev)) if int(prev[1][i]) & STRAIGHT] or [i for i in range(_count(prev)) if _ok(prev, i)]
  k = through.index(j) if j in through else min(range(len(through)), key=lambda n: abs(through[n] - j))
  t, n = len(through), _count(nxt)
  # 회전 전용 차로는 교차로 앞에서 새로 생기는 것으로 보고 직진 차로끼리 이어 붙임. 직진 차로가 모자라면 남는 만큼 회전 차로로 이어짐
  base = [i for i in range(n) if int(nxt[1][i]) & STRAIGHT] or list(range(n))
  b0, b1 = base[0], base[-1]
  width = b1 - b0 + 1
  if t <= width:
    lo, hi = b0, b1 - t + 1
  else:
    lo, hi = b1 - t + 1, b0
    if t <= n:
      lo, hi = max(0, lo), min(n - t, hi)
  return {max(0, min(n - 1, lo + k)), max(0, min(n - 1, hi + k))}


def _cost(pics, want=0):
  """want: 마지막 그림이 회전할 교차로일 때 그 회전 화살표(그쪽으로 갈 수 있는 차로만 셈). 첫 그림의 차로별 (앞으로 바꿀 차로 수). 갈 수 없는 차로는 빠짐."""
  nxt = None
  for n in range(len(pics) - 1, -1, -1):
    pic = pics[n]
    ways = [i for i in range(_count(pic)) if _ok(pic, i) and (n < len(pics) - 1 or not want or int(pic[2][i]) & want)]
    if not ways:
      return {}
    if nxt is None:
      cost = {j: 0.0 for j in ways}
    else:
      after, npic = nxt
      cost = {j: max(min(abs(p - q) + c for q, c in after.items()) for p in _entries(pic, j, npic)) for j in ways}
    nxt = (cost, pic)
  return nxt[0]


def pick(pics, turn_d, left):
  """pics: 가까운 순서의 [(거리, 화살표들, 갈 수 있는 화살표들, 기타 표시들)], turn_d: 회전까지(m).
  노란색으로 칠할 첫 그림의 차로 번호(왼쪽부터 0). 정할 수 없으면 None."""
  if not 0.0 < turn_d <= SHOW_M:
    return None
  use, found = [], False
  for pic in pics:
    if not 1 <= _count(pic) <= 16 or pic[0] > turn_d + SAME_M:
      break
    use.append(pic)
    if abs(pic[0] - turn_d) <= SAME_M:
      found = True
      # 60m 안에 그림이 둘이면 회전에 더 가까운 쪽까지
      if not any(abs(p[0] - turn_d) < abs(pic[0] - turn_d) for p in pics[len(use):]):
        break
  if not use:
    return None
  # 회전 그림이 안내와 맞지 않으면(그쪽으로 갈 수 있는 차로 없음) 비어 있게 되어 틀린 차로를 칠하지 않음
  cost = _cost(use, (LEFT_BITS if left else RIGHT_BITS) if found else 0)
  if not cost:
    return None
  if not found:                          # 회전할 교차로 그림이 아직 안 옴(교차로가 4개보다 많음): 그쪽 끝으로 갈수록 좋음
    edge = min(cost) if left else max(cost)
    cost = {j: c + abs(j - edge) for j, c in cost.items()}
  etc = use[0][3]
  low = min(cost.values())
  best = [j for j, c in cost.items() if c == low]
  star = [j for j in best if j < len(etc) and int(etc[j]) & RECOMMEND]
  best = star or best
  return min(best) if left else max(best)


def _pic(lane, moved):
  return (float(lane.distanceM) - moved, [int(v) for v in lane.turnInfo], [int(v) for v in lane.available], [int(v) for v in lane.etcInfo])


def _same(a, b):
  return a[1] == b[1] and a[2] == b[2]


class LaneGuide:
  """화면이 부름. (그릴 그림, 노란 차로 번호)를 돌려줌. 해당 없으면 (None, None)."""

  def __init__(self):
    self.key, self.seen, self.shown = None, None, None
    self.now, self.rx = None, {}         # 티맵 값을 받은 시각별로 그 뒤 실제로 달린 거리(m)
    self.near, self.near_t = None, 0     # 숨기 전까지 그리던 그림

  def _moved(self, lane, now_ns, step):
    """그 그림을 받은 뒤 달린 거리. 신호에 서 있는 동안 티맵이 다시 보내지 않아도 거리가 부풀지 않게 달린 만큼만 셈(12-26 교차검증)."""
    rx = int(lane.meta.receivedMonoTimeNanos)
    if rx not in self.fresh:
      self.fresh[rx] = self.rx[rx] + step if rx in self.rx else min(1.0, max(0.0, (now_ns - rx) / 1e9)) * self.v if rx > 0 else 0.0
    return self.fresh[rx]

  def update(self, navi, turn_info, turn_d, v_ego, now_ns):
    if turn_info not in (1, 2) or not 0.0 < turn_d <= SHOW_M:
      self.__init__()
      return None, None
    dt = 0.0 if self.now is None else min(0.5, max(0.0, (now_ns - self.now) / 1e9))
    self.now, self.v, self.fresh = now_ns, max(0.0, v_ego), {}
    step = dt * self.v
    pics = []
    for lane in navi.laneAhead:
      if lane.meta.present and int(lane.count) == len(lane.turnInfo) == len(lane.available):
        p = _pic(lane, self._moved(lane, now_ns, step))
        if p[0] > -10.0:
          pics.append(p)
    pics.sort(key=lambda p: p[0])
    cur = navi.laneCurrent
    if cur.meta.present and cur.visible and int(cur.count) == len(cur.turnInfo) == len(cur.available) > 0:
      c = _pic(cur, self._moved(cur, now_ns, step))
      # 화면의 그림과 같은 교차로부터 셈. 목록에 없으면 맨 앞에 붙임
      at = next((i for i, p in enumerate(pics) if _same(p, c) and abs(p[0] - c[0]) <= 40.0), None)
      if at is not None:
        pics = pics[at:]
      else:
        pics = [c] + [p for p in pics if p[0] > c[0] + 20.0]
    self.rx = self.fresh
    # 지금 그림이 잠깐 숨었다 나와도 1초는 그리던 교차로보다 앞(가까운) 그림으로 되돌아가지 않음
    if self.near is not None and pics and pics[0][0] < self.near[0] - step - 20.0 and not _same(pics[0], self.near) and now_ns - self.near_t < 1e9:
      at = next((i for i, p in enumerate(pics) if _same(p, self.near)), None)
      if at is not None:
        pics = pics[at:]
    elif pics:
      self.near, self.near_t = pics[0], now_ns
    if not pics:
      return None, None
    if self.near is not None and _same(pics[0], self.near):
      self.near = pics[0]
    lane = pick(pics, float(turn_d), turn_info == 1)
    # 거리 값이 흔들려 노란 차로가 깜박이지 않게: 같은 그림에서는 새 답이 5번 이어져야 바꿈
    key = (turn_info, tuple(pics[0][1]), tuple(pics[0][2]), tuple(pics[0][3]))
    if key != self.key:
      self.key, self.shown, self.seen = key, lane, None
    elif lane != self.shown:
      n = self.seen[1] + 1 if self.seen and self.seen[0] == lane else 1
      self.seen = (lane, n)
      if n >= 5:
        self.shown, self.seen = lane, None
    else:
      self.seen = None
    return pics[0], self.shown if pics[0][0] > -15.0 else None      # 지나온 교차로 그림이 남아 있으면 노랑은 지움
