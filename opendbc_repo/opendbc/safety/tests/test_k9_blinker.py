"""K9 깜빡이 주차 시험(k9-blinker-test 브랜치 전용): 판다가 주차 때만, 3초만, 순정 신호와 같은 모양만 내보내는지."""
import pytest

from opendbc.car.hyundai.k9_blinker_test import CGW1, LEFT, RIGHT, K9BlinkerTest, frame
from opendbc.safety.tests.libsafety import libsafety_py

LEGACY, PARAM = 23, 4 | 8 | 1024
IDLE = bytes.fromhex("03 00 80 88 c0 00 00 05")       # K9 로그 000001f8-0, P단
LAMP_R = bytes.fromhex("03 04 80 88 c0 02 10 45")     # K9 로그 000001f8-25, 진짜 오른쪽 깜빡이


class Panda:
  def __init__(self, param=PARAM, mode=LEGACY):
    self.s = libsafety_py.libsafety
    self.now = 5_000_000
    self.s.set_timer(self.now)
    assert self.s.set_safety_hooks(mode, param) == 0
    self.s.init_tests()
    self.s.set_timer(self.now)
    self.s.set_controls_allowed(False)

  def pkt(self, addr, dat, bus=0):
    return libsafety_py.make_CANPacket(addr, bus, dat)

  def rx(self, addr, dat, bus=0):
    p = self.pkt(addr, dat, bus)
    self.s.safety_rx_hook(p)
    out = libsafety_py.ffi.new("CANPacket_t *")
    return bytes(out[0].data[0:8]) if self.s.safety_rx_tx_hook(p, out) else None

  def tx(self, msg):
    return bool(self.s.safety_tx_hook(self.pkt(msg[0], msg[1], msg[2])))

  def step(self, us=0, gear=0, wheel=0, stock=IDLE):
    self.now += us
    self.s.set_timer(self.now)
    self.rx(0x367, bytes([0, 0, 0, 0, gear, 0, 0, 0]))
    w = wheel.to_bytes(2, 'little')
    self.rx(0x386, w * 4)
    return self.rx(CGW1, stock) if stock is not None else None


@pytest.mark.parametrize("side", (LEFT, RIGHT))
@pytest.mark.parametrize("lamp", (True, False))
def test_parked_frame_is_held_then_sent_behind_stock(side, lamp):
  p = Panda()
  p.step()
  f = frame(IDLE, side, lamp)
  p.s.safety_tx_buffered_for_fwd = False
  assert p.tx(f) and p.s.safety_tx_buffered_for_fwd       # 바로 보내지 않고 들고 있음
  assert p.step(50_000) == f[1]                           # 순정 신호 바로 뒤에 한 번
  assert p.step(100_000) is None                          # 두 번 보내지 않음


def test_right_frame_matches_the_real_k9_lamp():
  f = frame(bytes.fromhex("03 04 80 88 c0 00 10 05"), RIGHT, True)
  assert f == (0x541, LAMP_R, 0)


@pytest.mark.parametrize("kw", (dict(gear=5), dict(gear=6), dict(gear=7), dict(wheel=1), dict(stock=None),
                                dict(stock=bytes.fromhex("03 00 80 88 c0 02 00 45")),    # 운전자 레버
                                dict(stock=bytes.fromhex("03 00 80 88 c2 00 00 05"))))   # 비상등
def test_blocked_when_not_parked_or_driver_uses_lamps(kw):
  p = Panda()
  p.step(**kw)
  assert not p.tx(frame(IDLE, RIGHT, True))


def test_blocked_while_engaged_without_flag_and_in_other_modes():
  p = Panda()
  p.step()
  p.s.set_controls_allowed(True)
  assert not p.tx(frame(IDLE, RIGHT, True))
  for mode, param in ((LEGACY, 4 | 8), (8, PARAM), (0, 0)):   # 기능 표시 없음 / 다른 현대 모드 / 조용한 모드
    p = Panda(param, mode)
    p.step()
    assert not p.tx(frame(IDLE, RIGHT, True)), (mode, param)
    assert p.step(50_000) is None


def test_held_frame_dropped_if_state_changes_before_sending():
  for kw in (dict(gear=5), dict(wheel=3), dict(stock=bytes.fromhex("03 00 80 88 c0 04 00 05"))):
    p = Panda()
    p.step()
    assert p.tx(frame(IDLE, RIGHT, True))
    assert p.step(50_000, **kw) is None
  p = Panda()
  p.step()
  assert p.tx(frame(IDLE, RIGHT, True))
  assert p.step(200_000) is None                          # 너무 오래 들고 있던 것은 버림


def test_only_turn_signal_bits_may_differ():
  p = Panda()
  p.step()
  for i in range(8):
    for b in range(8):
      d = bytearray(IDLE)
      d[i] ^= 1 << b
      ok = (i, b) in ((5, 2), (5, 1))                     # 레버 자리 하나만 켠 것(등 꺼진 순간)만 허용
      assert p.tx((0x541, bytes(d), 0)) is ok, (i, b)
  assert not p.tx((0x541, frame(IDLE, RIGHT, True)[1], 2))
  both = bytearray(IDLE)
  both[5] |= 6
  assert not p.tx((0x541, bytes(both), 0))


def test_three_second_limit_and_rearm():
  p = Panda()
  p.step()
  sent = [bool(p.step(50_000) is not None or True) and p.tx(frame(IDLE, LEFT, True)) for _ in range(100)]   # 5초 내내 요청
  assert sent.index(False) in (59, 60, 61) and not any(sent[sent.index(False):])
  for _ in range(21):
    p.step(50_000)
  assert p.tx(frame(IDLE, LEFT, True))                    # 1초 쉰 뒤에만 다시


def test_other_tx_rules_unchanged():
  a, b = Panda(4 | 8), Panda(PARAM)
  for addr in range(0x800):
    for bus in (0, 1, 2):
      if addr != CGW1:
        m = (addr, bytes(8), bus)
        a = Panda(4 | 8)
        ra = a.tx(m)
        b = Panda(PARAM)
        assert ra == b.tx(m), (hex(addr), bus)


def test_host_side_one_shot():
  t = K9BlinkerTest()
  ms = 1_000_000
  assert t.update(2, 0, IDLE, 0, True) == []              # 켜진 채 부팅되면 실행 안 함
  assert t.update(0, 10 * ms, IDLE, 10 * ms, True) == []
  n = [bool(t.update(2, i * 10 * ms, IDLE, i * 10 * ms, True)) for i in range(2, 1000)]
  assert 45 <= sum(n) <= 50 and not any(n[295:])          # 60ms마다, 2.9초까지, 한 번만
  t.update(0, 0, IDLE, 0, True)
  assert t.update(1, 10 * ms, IDLE, 10 * ms, True)
  assert t.update(1, 80 * ms, IDLE, 80 * ms, False) == [] and t.update(1, 150 * ms, IDLE, 150 * ms, True) == []   # P에서 벗어나면 끝
  t.update(0, 0, IDLE, 0, True)
  assert t.update(1, 900 * ms, IDLE, 500 * ms, True) == []                                                        # 낡은 신호


def test_host_frames_pass_panda_for_whole_trial():
  for side in (LEFT, RIGHT):
    p, t = Panda(), K9BlinkerTest()
    p.step()
    t.update(0, 0, IDLE, 0, True)
    asked = passed = out = 0
    stock = IDLE
    for i in range(400):                                  # 4초, 10ms 주기, 순정 신호 100ms
      r = p.step(10_000, stock=stock if i % 10 == 0 else None)
      out += r is not None
      if r:                                               # 등이 실제로 켜져 순정 신호에도 표시되는 경우
        stock = bytes(x | (y & m) for x, y, m in zip(IDLE, r, (0, 0, 8, 0, 0, 0, 0, 0x40), strict=True))
      for m in t.update(side, p.now * 1000, stock, p.now * 1000, True):
        asked += 1
        passed += p.tx(m)
    assert asked == passed and asked > 40 and 26 <= out <= 31, (asked, passed, out)
