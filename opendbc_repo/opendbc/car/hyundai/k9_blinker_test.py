"""K9 깜빡이 주차 시험(시험 브랜치 k9-blinker-test 전용, 2026-12-22).

차의 깜빡이 상태 신호(CGW1, 0x541)를 그대로 베껴 한쪽 깜빡이 자리만 켠 뒤 3초 동안 보낸다.
바깥 등이 실제로 켜지는지는 모른다(팰리세이드는 켜졌고 K5 DL3는 계기판만 켜졌다고 함).
아이디어와 신호 자리: ssikssik/openpilot carrot-ssikssik (MIT).

P단, 바퀴 정지, 자율주행 꺼짐일 때만 보낸다. 같은 조건을 판다가 차 신호로 직접 다시 확인한다(safety_hyundai.h k9_blinker_*).
"""
CGW1 = 0x541
TRIAL_NS = 2_900_000_000     # 판다 한도 3초보다 조금 짧게
HALF_NS = 350_000_000        # 순정: 0.35초 켜짐 / 0.35초 꺼짐 (K9 로그 000001f8-25)
PERIOD_NS = 60_000_000
FRESH_NS = 250_000_000
LEFT, RIGHT = 1, 2


def frame(stock, side, lamp):
  data = bytearray(stock)
  data[5] |= 0x04 if side == LEFT else 0x02
  if lamp:
    if side == LEFT:
      data[2] |= 0x08
    else:
      data[7] |= 0x40
  return CGW1, bytes(data), 0


class K9BlinkerTest:
  """설정값이 0이었다가 1(왼쪽)·2(오른쪽)로 바뀔 때 한 번만 실행. 다시 하려면 0으로 돌렸다가 고른다."""

  def __init__(self):
    self.armed = False
    self.side = 0
    self.start = self.last = 0

  def update(self, selection, now, stock, stock_ts, parked):
    if selection not in (LEFT, RIGHT):
      self.armed, self.side = selection == 0, 0
      return []
    if self.armed:
      self.armed = False
      self.side, self.start, self.last = selection, now, 0
    # 운전자 레버·비상등이 켜지면 바로 끝
    idle = len(stock) == 8 and not (stock[4] & 0x06 or stock[5] & 0x06)
    if selection != self.side or not parked or not idle or stock_ts <= 0 or not 0 <= now - stock_ts <= FRESH_NS or now - self.start >= TRIAL_NS:
      self.side = 0
      return []
    if self.last and now - self.last < PERIOD_NS:
      return []
    self.last = now
    clean = bytearray(stock)
    clean[2] &= ~0x18 & 0xFF     # 차가 우리 신호를 따라 켜서 되돌려 준 등 표시는 빼고 새로 만듦
    clean[7] &= ~0xC0 & 0xFF
    return [frame(clean, self.side, (now - self.start) // HALF_NS % 2 == 0)]
