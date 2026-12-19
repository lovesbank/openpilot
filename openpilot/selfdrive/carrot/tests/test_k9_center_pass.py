from openpilot.selfdrive.controls.lib.desire_lib.edge_avoid import EdgeAvoider, EdgeConfig, EdgeInput

XS = [0.0, 100.0]


def step(e, n, v=5.0, obj_y=1.33, onc=(), road_ok=True, x0=15.0):
  st = []
  for i in range(n):
    x = x0 - v * 0.05 * i
    inp = EdgeInput(dt=0.05, v_ego=v, lat_active=True, lane_change_active=False, driver_steering=False,
                    leads=[(0.9, x, obj_y, 0.0)], radar=[(x, obj_y, 0.0)], left_line=(XS, [-1.75] * 2), right_line=(XS, [1.75] * 2),
                    lane_probs=(0.9, 0.9), center_road_ok=road_ok, oncoming=onc)
    e.update(inp)
    st.append(e.state)
  return st


def test_center_pass_needs_clear_oncoming_lane():
  e = EdgeAvoider(EdgeConfig(mode=2, center_mode=True))
  st = step(e, 30)
  assert 'centerwait' in st and st[-1] in ('center', 'centermove') and e.target.offset < -1.0      # 1초 뒤 시작, 왼쪽으로
  e = EdgeAvoider(EdgeConfig(mode=2, center_mode=True))
  st = step(e, 40, onc=((120.0, -3.5, -15.0),))
  assert 'center' not in st and 'centermove' not in st and e.offset_cmd == 0.0                       # 마주 오는 차: 기다림
  e = EdgeAvoider(EdgeConfig(mode=2, center_mode=True))
  assert all(s not in ('center', 'centermove', 'centerwait') for s in step(e, 40, road_ok=False))   # 고속도로 등: 하지 않음
  e = EdgeAvoider(EdgeConfig(mode=2, center_mode=False))
  assert all(s not in ('center', 'centermove', 'centerwait') for s in step(e, 40))                 # 끔
  e = EdgeAvoider(EdgeConfig(mode=2, center_mode=True))
  step(e, 30)
  step(e, 3, onc=((100.0, -3.5, -15.0),), x0=12.0)                                                    # 옆에 닿기 전 발견: 거둠
  assert e.state == 'centerwait' and not e.target.center_go
  e = EdgeAvoider(EdgeConfig(mode=2, center_mode=True))
  assert all(s not in ('center', 'centermove') for s in step(e, 40, v=12.0, x0=60.0))             # 시속 43: 시작 안 함
