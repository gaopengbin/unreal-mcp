"""
场景构建脚本 - 通过 unreal-mcp TCP 协议用蓝图工作流搭建一个小型展示场景
包含：地面、建筑方块、柱子、球体装饰、灯光
"""
import socket
import json
import sys
import time

HOST = '127.0.0.1'
PORT = 55557

def _send_once(cmd, params):
    """单次发送"""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(30)
    s.connect((HOST, PORT))
    payload = json.dumps({'type': cmd, 'params': params})
    s.sendall(payload.encode() + b'\n')
    data = b''
    brace_depth = 0
    started = False
    try:
        while True:
            chunk = s.recv(4096)
            if not chunk:
                break
            data += chunk
            for byte in chunk:
                c = chr(byte)
                if c == '{':
                    brace_depth += 1
                    started = True
                elif c == '}':
                    brace_depth -= 1
                if started and brace_depth == 0:
                    raise StopIteration
    except (socket.timeout, StopIteration):
        pass
    s.close()
    return data

def send(cmd, params=None, retries=2):
    """发送 TCP 命令到 UE MCP 插件，带重试和命令间隔"""
    if params is None:
        params = {}
    for attempt in range(retries + 1):
        data = _send_once(cmd, params)
        text = data.decode('utf-8-sig').strip().replace('\r\n', '\n').replace('\t', '  ')
        if text:
            try:
                result = json.loads(text)
                time.sleep(0.3)  # 命令间隔，防止服务器过载
                return result
            except json.JSONDecodeError as e:
                print(f"  JSON parse error: {e}")
                print(f"  Raw: {text[:200]}")
                return {"status": "error", "error": str(e)}
        if attempt < retries:
            print(f"  (empty response, retry {attempt+1}...)")
            time.sleep(2)
    return {"status": "error", "error": "empty response after retries"}

def ok(result, step_name):
    """检查结果，失败则报错但继续"""
    status = result.get('status', 'unknown')
    if status == 'success':
        print(f"  ✓ {step_name}")
        return True
    else:
        err = result.get('error', 'unknown error')
        # 如果蓝图已存在，视为成功
        if 'already exists' in str(err):
            print(f"  ✓ {step_name} (already exists)")
            return True
        print(f"  ✗ {step_name}: {err}")
        return False

def create_bp_with_mesh(bp_name, mesh_path, scale=None):
    """创建蓝图→添加网格组件→设置mesh→编译"""
    print(f"\n[Blueprint] {bp_name}")
    
    r = send('create_blueprint', {'name': bp_name, 'parent_class': 'Actor'})
    if not ok(r, 'create_blueprint'):
        return False
    
    r = send('add_component_to_blueprint', {
        'blueprint_name': bp_name,
        'component_type': 'StaticMesh',
        'component_name': 'Mesh'
    })
    if not ok(r, 'add_component'):
        return False
    
    r = send('set_static_mesh_properties', {
        'blueprint_name': bp_name,
        'component_name': 'Mesh',
        'static_mesh': mesh_path
    })
    if not ok(r, 'set_mesh'):
        return False
    
    r = send('compile_blueprint', {'blueprint_name': bp_name})
    if not ok(r, 'compile'):
        return False
    
    return True

def spawn(bp_name, actor_name, loc, rot=None, scale=None):
    """生成蓝图实例"""
    params = {
        'blueprint_name': bp_name,
        'actor_name': actor_name,
        'location': {'x': loc[0], 'y': loc[1], 'z': loc[2]}
    }
    if rot:
        params['rotation'] = {'pitch': rot[0], 'yaw': rot[1], 'roll': rot[2]}
    r = send('spawn_blueprint_actor', params)
    spawned = ok(r, f'spawn {actor_name}')
    
    # 设置缩放（spawn_blueprint_actor 不直接支持 scale）
    if spawned and scale:
        r = send('set_actor_transform', {
            'actor_name': actor_name,
            'scale': {'x': scale[0], 'y': scale[1], 'z': scale[2]}
        })
        ok(r, f'scale {actor_name}')
    
    return spawned

def spawn_light(actor_name, loc, light_type='PointLight', intensity=None, color=None):
    """直接生成灯光 Actor"""
    r = send('spawn_actor', {
        'actor_name': actor_name,
        'actor_class': light_type,
        'location': {'x': loc[0], 'y': loc[1], 'z': loc[2]}
    })
    return ok(r, f'light {actor_name}')

# ==================== 主流程 ====================

print("=" * 60)
print("开始搭建场景")
print("=" * 60)

# --- 第一阶段：创建蓝图模板 ---
print("\n>>> 阶段一：创建蓝图模板")

blueprints = {
    'BP_Ground':    '/Engine/BasicShapes/Plane',
    'BP_Cube':      '/Engine/BasicShapes/Cube',
    'BP_Sphere':    '/Engine/BasicShapes/Sphere',
    'BP_Cylinder':  '/Engine/BasicShapes/Cylinder',
    'BP_Cone':      '/Engine/BasicShapes/Cone',
}

for name, mesh in blueprints.items():
    if not create_bp_with_mesh(name, mesh):
        print(f"  !! 跳过 {name}")

# --- 第二阶段：清理默认Actors（保留必要的） ---
print("\n>>> 阶段二：生成场景对象")

# 地面 (大平面)
spawn('BP_Ground', 'Ground', [0, 0, 0], scale=[20, 20, 1])

# 中央高台
spawn('BP_Cube', 'CentralPlatform', [0, 0, 50], scale=[3, 3, 0.5])

# 建筑群 - 四个角的方块塔
towers = [
    ('Tower_NE', [500, 500, 150],  [1.5, 1.5, 3]),
    ('Tower_NW', [-500, 500, 150], [1.5, 1.5, 3]),
    ('Tower_SE', [500, -500, 150], [1.5, 1.5, 3]),
    ('Tower_SW', [-500, -500, 150],[1.5, 1.5, 3]),
]
for name, loc, scl in towers:
    spawn('BP_Cube', name, loc, scale=scl)

# 圆柱走廊 - 沿 X 轴排列
for i in range(5):
    x = -400 + i * 200
    spawn('BP_Cylinder', f'Pillar_L{i}', [x, 250, 100], scale=[0.5, 0.5, 2])
    spawn('BP_Cylinder', f'Pillar_R{i}', [x, -250, 100], scale=[0.5, 0.5, 2])

# 球体装饰 - 塔顶
for name_suffix, base_loc in [('NE', [500, 500]), ('NW', [-500, 500]), ('SE', [500, -500]), ('SW', [-500, -500])]:
    spawn('BP_Sphere', f'Orb_{name_suffix}', [base_loc[0], base_loc[1], 350], scale=[0.8, 0.8, 0.8])

# 锥体 - 中央装饰
spawn('BP_Cone', 'CentralCone', [0, 0, 120], scale=[1.5, 1.5, 2])

# 小方块围栏
for i in range(8):
    import math
    angle = i * (2 * math.pi / 8)
    x = 300 * math.cos(angle)
    y = 300 * math.sin(angle)
    spawn('BP_Cube', f'Fence_{i}', [x, y, 30], scale=[0.3, 0.3, 0.6])

# --- 第三阶段：灯光 ---
print("\n>>> 阶段三：添加灯光")

spawn_light('MainLight', [0, 0, 800], 'PointLight')
spawn_light('Light_NE', [500, 500, 400], 'PointLight')
spawn_light('Light_NW', [-500, 500, 400], 'PointLight')
spawn_light('Light_SE', [500, -500, 400], 'PointLight')
spawn_light('Light_SW', [-500, -500, 400], 'PointLight')

# --- 第四阶段：设置摄影机视角 ---
print("\n>>> 阶段四：调整视角")
r = send('focus_viewport', {'location': {'x': -800, 'y': -800, 'z': 600}, 'rotation': {'pitch': -30, 'yaw': 45, 'roll': 0}})
ok(r, 'focus_viewport')

# --- 截图 ---
print("\n>>> 截图保存")
r = send('take_screenshot', {'filename': 'scene_final'})
ok(r, 'take_screenshot')

print("\n" + "=" * 60)
print("场景搭建完成！")
print("=" * 60)
