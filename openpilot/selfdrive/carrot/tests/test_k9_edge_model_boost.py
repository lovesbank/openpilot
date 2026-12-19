"""K9 길가 정차 차량 비켜가기: 모델이 스스로 비키면 K9이 더 보탬 (2026-12-19)."""
from openpilot.selfdrive.controls.lib.desire_lib.edge_avoid import EdgeAvoider, EdgeConfig, EdgeInput

XS = [0.0, 100.0]


def run(path_y, n=40, v=8.0, obj_y=2.6, x0=40.0):
  e = EdgeAvoider(EdgeConfig(mode=2))
  for i in range(n):
    x = x0 - v * 0.05 * i
    inp = EdgeInput(dt=0.05, v_ego=v, lat_active=True, lane_change_active=False, driver_steering=False,
                    leads=[(0.9, x, obj_y, 0.0)], radar=[(x, obj_y, 0.0)], left_line=(XS, [-1.75] * 2), right_line=(XS, [1.75] * 2),
                    lane_probs=(0.9, 0.9), path=(XS, [path_y] * 2) if path_y is not None else None)
    e.update(inp)
  return e


def test_model_dodging_gets_extra_margin():
  base = run(None)                     # 모델 경로 정보 없음: K9 자체 목표만
  boosted = run(-0.4)                  # 모델이 물체 반대쪽(왼쪽)으로 0.4m 비킴 → K9이 0.3m 더: 목표 -0.7
  assert boosted.target is not None and boosted.model_off is not None
  assert boosted.offset_cmd < base.offset_cmd - 0.1 and abs(boosted.offset_cmd - (-0.7)) < 0.02   # K9 자체(옆 간격 1m) → 모델 -0.4에 0.3 보태 -0.7
  assert boosted.offset_cmd >= -0.8 - 1e-6        # 차로 안 최대 폭(0.8) 넘지 않음


def test_no_boost_when_model_not_dodging():
  a, b = run(None), run(0.0)
  assert abs(a.offset_cmd - b.offset_cmd) < 1e-6
