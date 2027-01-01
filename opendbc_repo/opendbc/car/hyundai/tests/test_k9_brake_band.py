"""K9(2027-01-01): 저속에서 감속 명령의 허용 오차 띠(ComfortBandUpper)를 좁힌다. 근거는 carcontroller.k9_brake_band_upper 주석."""
import numpy as np

from opendbc.car.hyundai.carcontroller import k9_brake_band_upper


def stock(accel):
  return float(np.clip(0.9 + accel * 0.2, 0, 1.2))


def band(accel, kph, mode=1):
  return k9_brake_band_upper(stock(accel), accel, kph / 3.6, mode)


def test_off_and_accelerating_unchanged():
  for accel in (-2.0, -0.7, -0.1, 0.0, 0.5, 2.0):
    for kph in (0, 10, 30, 100):
      assert band(accel, kph, mode=0) == stock(accel)
  for accel in (0.0, 0.3, 1.5):
    for kph in (0, 10, 30, 100):
      assert band(accel, kph) == stock(accel)


def test_low_speed_brake_request_must_really_brake():
  # 1월 1일 14:58: 명령 -0.67, 시속 2로 4초 기어감. 원래 띠 위끝은 +0.10(브레이크 없이도 허용) → 이제 -0.3 아래
  assert -0.67 + stock(-0.67) > 0.0
  assert -0.67 + band(-0.67, 2.2) < -0.3
  for kph in (0, 2, 10, 20):
    for accel in np.arange(-3.5, -0.29, 0.05):
      edge = accel + band(accel, kph)
      assert edge <= -0.12, (accel, kph, edge)           # 감속 명령 -0.3 이상이면 반드시 감속
      assert edge <= 0.72 * accel + 0.15, (accel, kph, edge)   # 대략 명령의 70% 넘게
      assert 0.1 <= band(accel, kph) <= stock(accel)


def test_never_wider_than_stock_and_smooth():
  for kph in np.arange(0, 60, 2.5):
    prev = None
    for accel in np.arange(-3.5, 0.5, 0.01):
      b = band(accel, kph)
      assert b <= stock(accel) + 1e-9
      if prev is not None:
        assert abs(b - prev) < 0.04, (accel, kph)           # 명령이 0을 지날 때 튀지 않음
      prev = b
  for accel in (-2.0, -1.0, -0.5):
    prev = None
    for kph in np.arange(0, 60, 0.5):
      b = band(accel, kph)
      if prev is not None:
        assert abs(b - prev) < 0.02 and b >= prev - 1e-9     # 속도가 오를수록 원래 값으로
      prev = b


def test_high_speed_unchanged():
  for accel in (-3.0, -1.0, -0.4, -0.05):
    for kph in (40, 60, 110):
      assert band(accel, kph) == stock(accel)
