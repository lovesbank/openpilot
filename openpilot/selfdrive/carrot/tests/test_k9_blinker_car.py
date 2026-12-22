"""K9 깜빡이 주차 시험이 차 제어 프로그램(card)을 죽이지 않는지: 빈 상태 첫 프레임부터 실제 인터페이스로 돌려 본다."""
import pytest

from opendbc.car import structs
from openpilot.common.params import Params
from opendbc.car.hyundai.values import CAR, HyundaiSafetyFlags
from opendbc.car.hyundai.k9_blinker_test import CGW1

IDLE = bytes.fromhex("03 00 80 88 c0 00 00 05")


@pytest.fixture(autouse=True)
def _all_param_keys():
  """클라우드 시험용 가짜 Params는 '} }'처럼 띄어 쓴 줄의 키를 못 읽는다. 그런 키도 기본값으로 읽히게 채운다(실제 기기는 해당 없음)."""
  try:
    import os
    import re
    import params_stub
  except ImportError:
    yield
    return
  txt = open(os.path.join(params_stub.ROOT, 'openpilot/common/params_keys.h')).read()
  added = []
  for m in re.finditer(r'\{"(\w+)",\s*\{([^{}]*)\}\s*\}', txt):
    if m.group(1) not in params_stub.KEYS:
      parts = [x.strip() for x in m.group(2).split(',')]
      typ = next((x for x in parts if x in ('STRING', 'BOOL', 'INT', 'FLOAT', 'TIME', 'JSON', 'BYTES')), 'STRING')
      dm = re.search(r'"((?:[^"\\]|\\.)*)"\s*$', m.group(2).strip())
      params_stub.KEYS[m.group(1)] = (typ, dm.group(1) if dm else None)
      added.append(m.group(1))
  old = params_stub.STORE.get("FingerPrints")
  params_stub.STORE["FingerPrints"] = "{0:{},1:{},2:{},3:{}}"   # 기기에서는 card가 미리 채움
  yield
  for k in added:
    params_stub.KEYS.pop(k, None)
  if old is None:
    params_stub.STORE.pop("FingerPrints", None)
  else:
    params_stub.STORE["FingerPrints"] = old


def _interface(car):
  from opendbc.car.car_helpers import interfaces
  CI = interfaces[car]
  CP = CI.get_non_essential_params(car)
  return CI(CP), CP


@pytest.mark.parametrize("car", (CAR.KIA_K9, CAR.HYUNDAI_SONATA))
def test_first_frames_do_not_raise(car):
  ci, CP = _interface(car)
  for i in range(3):
    ci.update([(i * 10_000_000, [])])
    ci.apply(structs.CarControl().as_reader(), i * 10_000_000)
  is_k9 = car == CAR.KIA_K9
  assert (ci.CC.k9_blinker_test is not None) is is_k9


def test_flag_only_on_k9_legacy():
  _, CP = _interface(CAR.KIA_K9)
  assert CP.safetyConfigs[0].safetyParam & HyundaiSafetyFlags.K9_BLINKER_TEST
  _, CP = _interface(CAR.HYUNDAI_SONATA)
  assert not any(c.safetyParam & HyundaiSafetyFlags.K9_BLINKER_TEST for c in CP.safetyConfigs)


def _run(gear, wheel=0, select=2, engaged=False):
  ci, _ = _interface(CAR.KIA_K9)
  c = structs.CarControl()
  c.enabled = engaged
  cc = c.as_reader()
  t, sent = 0, []
  for i in range(500):
    t += 10_000_000
    msgs = [(0x386, wheel.to_bytes(2, 'little') * 4, 0)]
    if i % 2 == 0 and gear is not None:
      msgs.append((0x367, bytes([0, 0, 0, 0, gear, 0, 0, 0]), 0))
    if i % 10 == 0:
      msgs.append((CGW1, IDLE, 0))
    ci.update([(t, msgs)])
    if i == 60:
      Params().put_int("K9BlinkerTest", select)      # 차 쪽은 0.5초마다 설정을 다시 읽음
    _, out = ci.apply(cc, t)
    assert all(m[0] != CGW1 or m[2] == 0 for m in out)
    sent += [i for m in out if m[0] == CGW1]
  Params().put_int("K9BlinkerTest", 0)
  return sent


def test_k9_sends_three_seconds_only_when_parked():
  sent = _run(0)
  assert sent and 60 <= sent[0] <= 111 and sent[-1] - sent[0] <= 291 and 40 <= len(sent) <= 50
  assert _run(0, select=0) == []
  assert _run(5) == [] and _run(7) == [] and _run(6) == []      # D, R, N
  assert _run(None) == []                                        # 기어 신호가 없으면 안 보냄
  assert _run(0, wheel=20) == []                                 # 바퀴가 구르면 안 보냄
  assert _run(0, engaged=True) == []                             # 자율주행 켜짐
