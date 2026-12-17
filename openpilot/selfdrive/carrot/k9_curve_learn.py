"""K9 '내 운전 배우기': 운전자가 직접 속도를 정해 지나간 커브의 옆 방향 가속을 반경별로 모아
커브 목표 속도를 운전자 기준에 맞춘다.

- 배우는 때: 커브(반경 400m 이하가 2초 이상, 시속 30 이상)를 지나는 동안 운전자가 속도를 정한 비율이 70% 이상
  (악셀을 밟았거나 속도 제어가 꺼져 있음)이고 브레이크는 거의 밟지 않은 경우. 한 커브에서 한 개의 값(최대 옆 방향 가속).
- 쓰는 때(모드 2): 같은 반경대 자료가 5개 이상이면 그 중앙값을 커브 목표의 옆 방향 가속으로 쓴다.
  아무리 빨리 배워도 상한 2.15(실제 약 2.5m/s²), 하한 1.2. 자료가 모자란 반경대는 기존 설정(AutoCurveSpeedFactor) 그대로.
- 곡률은 주행 모델이 본 값(커브 속도 계산과 같은 기준)이라 따로 환산하지 않는다.

모드: 0 끔, 1 배우기만(기본), 2 배운 값 적용. 외부 의존성 없음(차량 코드와 시험에서 같이 씀)."""
import json

BINS = ((0, 60), (60, 100), (100, 150), (150, 250), (250, 400))
MIN_SAMPLES = 5
KEEP = 20
BUDGET_LO, BUDGET_HI = 1.2, 2.15
MIN_SPEED = 30 / 3.6
CURVE_ON, CURVE_OFF = 1 / 400, 1 / 500
MIN_DURATION = 2.0


def bin_index(radius):
  for i, (a, b) in enumerate(BINS):
    if a <= radius < b:
      return i
  return None


class CurveLearner:
  def __init__(self, data=""):
    self.samples = [[] for _ in BINS]
    self.load(data)
    self._reset_event()
    self.dirty = False
    self.last = ""          # 마지막으로 배운 내용(기록용)

  def _reset_event(self):
    self.t = 0.0
    self.n = 0
    self.n_driver = 0
    self.n_brake = 0
    self.peak_k = 0.0
    self.peak_lat = 0.0
    self.sign = 0

  def load(self, data):
    try:
      raw = json.loads(data) if data else {}
      for i, key in enumerate(f"{a}-{b}" for a, b in BINS):
        vals = [float(v) for v in raw.get(key, []) if 0.2 <= float(v) <= 4.0]
        self.samples[i] = vals[-KEEP:]
    except Exception:
      self.samples = [[] for _ in BINS]

  def dump(self):
    return json.dumps({f"{a}-{b}": [round(v, 2) for v in s] for (a, b), s in zip(BINS, self.samples)}, separators=(",", ":"))

  def update(self, dt, v_ego, curvature, driver_speed, brake):
    """매 주기 호출. 커브 하나가 끝나 새 값을 배웠으면 True."""
    k = abs(curvature)
    sign = 1 if curvature > 0 else -1
    in_curve = v_ego >= MIN_SPEED and k >= (CURVE_OFF if self.n else CURVE_ON) and (self.n == 0 or sign == self.sign)
    if in_curve:
      if self.n == 0:
        self.sign = sign
      self.n += 1
      self.t += dt
      self.n_driver += 1 if driver_speed else 0
      self.n_brake += 1 if brake else 0
      self.peak_k = max(self.peak_k, k)
      self.peak_lat = max(self.peak_lat, v_ego * v_ego * k)
      return False
    learned = False
    if self.n and self.t >= MIN_DURATION and self.peak_k > 0:
      i = bin_index(1.0 / self.peak_k)
      if (i is not None and self.n_driver >= 0.7 * self.n and self.n_brake <= 0.1 * self.n and 0.3 <= self.peak_lat <= 4.0):
        self.samples[i] = (self.samples[i] + [self.peak_lat])[-KEEP:]
        self.dirty = learned = True
        self.last = f"R{1.0 / self.peak_k:.0f}:lat{self.peak_lat:.2f}:n{len(self.samples[i])}"
    self._reset_event()
    return learned

  def budget(self, curvature):
    """배운 옆 방향 가속(m/s²). 자료가 모자라면 None."""
    k = abs(curvature)
    if k < 1e-6:
      return None
    i = bin_index(1.0 / k)
    if i is None or len(self.samples[i]) < MIN_SAMPLES:
      return None
    s = sorted(self.samples[i])
    return min(BUDGET_HI, max(BUDGET_LO, s[len(s) // 2]))
