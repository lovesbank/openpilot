from openpilot.selfdrive.carrot import k9_presets as kp


class FakeParams:
  def __init__(self, store, known=None):
    self.s = dict(store); self.known = known
  def check_key(self, k): return self.known is None or k in self.known
  def get_int(self, k): return int(self.s.get(k, 0))
  def put_int(self, k, v): self.s[k] = int(v)
  def get_bool(self, k): return bool(self.s.get(k, False))
  def put_bool(self, k, v): self.s[k] = bool(v)


def test_applies_once_and_keeps_later_manual_changes():
  p = FakeParams({"K9PresetVersion": 0, "CustomSteerMax": 409, "K9EdgeAvoidMode": 1, "CustomSR": 140})
  changed = kp.apply_k9_presets(p)
  assert ("CustomSteerMax", 409, 450) in changed and ("K9EdgeAvoidMode", 1, 2) in changed
  assert all(c[0] != "CustomSR" for c in changed)          # 이미 같은 값은 건드리지 않음
  assert p.s["K9PresetVersion"] == kp.PRESETS[-1][0]
  p.s["CustomSteerMax"] = 409                               # 진욱님이 메뉴에서 되돌림
  p.s["AutoTurnControlSpeedTurn"] = 0
  assert kp.apply_k9_presets(p) == [] and p.s["CustomSteerMax"] == 409 and p.s["AutoTurnControlSpeedTurn"] == 0


def test_skips_keys_missing_on_this_branch():
  p = FakeParams({"K9PresetVersion": 0}, known={"K9PresetVersion", "CustomSteerMax"})
  changed = kp.apply_k9_presets(p)
  assert [c[0] for c in changed] == ["CustomSteerMax"] and "K9LowSpeedTurnMin" not in p.s


def test_preset_keys_exist_in_params_keys():
  import os, re
  root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))
  txt = open(os.path.join(root, 'openpilot/common/params_keys.h')).read()
  assert '{"K9PresetVersion",' in txt
  missing = [k for _, v in kp.PRESETS for k in v if f'{{"{k}",' not in txt]
  assert missing in ([], ["K9LowSpeedTurnMin"])             # k9(기존 모델) 브랜치에는 저속 회전 항목이 없음


def test_bool_values_use_bool_api_and_manual_values_are_recorded():
  p = FakeParams({"K9PresetVersion": 0, "ModelPathIndicator": False, "AutoBlinkerControl": 1})
  changed = kp.apply_k9_presets(p)
  assert ("ModelPathIndicator", False, True) in changed and p.s["ModelPathIndicator"] is True
  assert all(c[0] != "AutoBlinkerControl" for c in changed)
  v = dict(kp.PRESETS[0][1])
  assert (v["K9AtcForkStartDist"], v["K9HighwayRampMin"], v["AutoTurnControlHighwaySpeed"]) == (700, 68, 80)


def test_bundle_2_applies_on_top_of_bundle_1():
  p = FakeParams({"K9PresetVersion": 1, "CustomSteerMax": 409, "AutoTurnControlSpeedTurn": 0, "K9AtcTurnStartDist": 0})
  changed = kp.apply_k9_presets(p)
  assert {"AutoTurnControlSpeedTurn", "K9AtcTurnStartDist"} <= {c[0] for c in changed}
  assert (p.s["AutoTurnControlSpeedTurn"], p.s["K9AtcTurnStartDist"], p.s["CustomSteerMax"], p.s["K9PresetVersion"]) == (15, 700, 409, kp.PRESETS[-1][0])


def test_bundle_3_accel_and_comfort_brake():
  p = FakeParams({"K9PresetVersion": 2, "CruiseMaxVals0": 180, "CruiseMaxVals3": 95, "CruiseMaxVals4": 80, "ComfortBrake": 220})
  kp.apply_k9_presets(p)
  assert (p.s["CruiseMaxVals0"], p.s["CruiseMaxVals1"], p.s["CruiseMaxVals2"], p.s["CruiseMaxVals3"], p.s["CruiseMaxVals4"], p.s["ComfortBrake"]) == (130, 110, 90, 75, 80, 200)


def test_preset_values_within_menu_range():
  import json, os
  root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))
  items = {i["name"]: i for i in json.load(open(os.path.join(root, 'openpilot/selfdrive/carrot_settings.json'), encoding='utf-8'))["params"] if "name" in i}
  for _, values in kp.PRESETS:
    for k, v in values.items():
      if k in items and not isinstance(v, bool) and "min" in items[k] and "max" in items[k]:
        assert items[k]["min"] <= v <= items[k]["max"], (k, v)
