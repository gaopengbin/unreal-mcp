"""
场景构建脚本 v5 - 每条命令独立TCP连接，0.15s间隔，带重试机制
"""
import socket
import json
import time
import math

HOST = '127.0.0.1'
PORT = 55557
DELAY = 0.15
MAX_RETRIES = 3

def send_cmd(cmd, params=None, timeout=15):
    """单次TCP连接发一条命令，收一个响应"""
    if params is None:
        params = {}
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(timeout)
    try:
        sock.connect((HOST, PORT))
        payload = json.dumps({'type': cmd, 'params': params})
        sock.sendall(payload.encode())
        
        data = b''
        depth = 0
        started = False
        try:
            while True:
                chunk = sock.recv(4096)
                if not chunk:
                    break
                data += chunk
                for b in chunk:
                    c = chr(b)
                    if c == '{':
                        depth += 1
                        started = True
                    elif c == '}':
                        depth -= 1
                    if started and depth == 0:
                        raise StopIteration
        except StopIteration:
            pass
        except socket.timeout:
            return None
        
        text = data.decode('utf-8-sig').strip()
        if not text:
            return None
        return json.loads(text)
    except (ConnectionRefusedError, OSError) as e:
        return None
    finally:
        sock.close()

def cmd(name, params=None, label=None):
    """带重试的命令发送"""
    tag = label or name
    for attempt in range(MAX_RETRIES):
        r = send_cmd(name, params)
        time.sleep(DELAY)
        if r and r.get('status') == 'success':
            return r
        if r and 'already exists' in str(r.get('error', '')):
            return r
        if attempt < MAX_RETRIES - 1:
            time.sleep(1.0)  # 重试前等一下
    print(f"  ✗ {tag} (重试{MAX_RETRIES}次失败)")
    return r

def ok(result, tag):
    if result and result.get('status') == 'success':
        print(f"  ✓ {tag}")
        return True
    if result and 'already exists' in str(result.get('error', '')):
        print(f"  ✓ {tag} (exists)")
        return True
    err = result.get('error', '?') if result else 'no response'
    print(f"  ✗ {tag}: {err}")
    return False

def create_bp(name, mesh):
    """创建蓝图 → 加组件 → 设mesh → 编译"""
    print(f"\n  [BP] {name}")
    if not ok(cmd('create_blueprint', {'name': name, 'parent_class': 'Actor'}), 'create'):
        return False
    if not ok(cmd('add_component_to_blueprint', {'blueprint_name': name, 'component_type': 'StaticMesh', 'component_name': 'Mesh'}), 'component'):
        return False
    if not ok(cmd('set_static_mesh_properties', {'blueprint_name': name, 'component_name': 'Mesh', 'static_mesh': mesh}), 'mesh'):
        return False
    if not ok(cmd('compile_blueprint', {'blueprint_name': name}), 'compile'):
        return False
    return True

def spawn(bp, name, loc, rot=None, scale=None):
    """生成蓝图Actor，带位置/旋转/缩放"""
    params = {
        'blueprint_name': bp,
        'actor_name': name,
        'location': list(loc)
    }
    if rot:
        params['rotation'] = list(rot)
    r = cmd('spawn_blueprint_actor', params, label=f'spawn {name}')
    spawned = ok(r, f'spawn {name}')
    if spawned and scale:
        # SpawnActor不应用scale，必须单独设置
        cmd('set_actor_transform', {
            'name': name,
            'scale': list(scale)
        }, label=f'scale {name}')
    return spawned

def light(name, loc):
    r = cmd('spawn_actor', {
        'type': 'PointLight',
        'name': name,
        'location': list(loc)
    }, label=f'light {name}')
    return ok(r, f'light {name}')

# ==================== MAIN ====================
print("=" * 50)
print("场景构建 v5 (一次性连接 + 重试)")
print("=" * 50)

# 先 ping 确认服务器
r = send_cmd('ping')
if not r:
    print("错误: 无法连接 UE MCP 服务器")
    exit(1)
print("[✓] MCP 服务器在线\n")

# ── 阶段1: 蓝图模板 ──
print(">>> 阶段1: 创建蓝图模板")
shapes = {
    'BP_Ground':   '/Engine/BasicShapes/Plane',
    'BP_Cube':     '/Engine/BasicShapes/Cube',
    'BP_Sphere':   '/Engine/BasicShapes/Sphere',
    'BP_Cylinder': '/Engine/BasicShapes/Cylinder',
    'BP_Cone':     '/Engine/BasicShapes/Cone',
}
bp_ok = True
for name, mesh in shapes.items():
    if not create_bp(name, mesh):
        bp_ok = False
        print(f"  [!] {name} 蓝图创建失败，跳过后续")
        break

if not bp_ok:
    print("\n蓝图创建失败，终止。")
    exit(1)

# ── 阶段2: 场景对象 ──
print("\n>>> 阶段2: 生成场景对象")

# 地面 (20x20x1 缩放 = 2000x2000cm)
spawn('BP_Ground', 'Ground', [0, 0, 0], scale=[20, 20, 1])

# 中央平台
spawn('BP_Cube', 'Platform', [0, 0, 50], scale=[3, 3, 0.5])

# 四角塔楼
for tag, x, y in [('NE', 500, 500), ('NW', -500, 500), ('SE', 500, -500), ('SW', -500, -500)]:
    spawn('BP_Cube', f'Tower_{tag}', [x, y, 150], scale=[1.5, 1.5, 3])
    spawn('BP_Sphere', f'Orb_{tag}', [x, y, 350], scale=[0.8, 0.8, 0.8])

# 柱廊 (2排，每排5根)
for i in range(5):
    x = -400 + i * 200
    spawn('BP_Cylinder', f'PillarL{i}', [x, 250, 100], scale=[0.5, 0.5, 2])
    spawn('BP_Cylinder', f'PillarR{i}', [x, -250, 100], scale=[0.5, 0.5, 2])

# 中央锥体
spawn('BP_Cone', 'CenterCone', [0, 0, 120], scale=[1.5, 1.5, 2])

# 围栏柱 (8根，圆形排列)
for i in range(8):
    a = i * math.pi / 4
    spawn('BP_Cube', f'Post{i}', [300*math.cos(a), 300*math.sin(a), 30], scale=[0.3, 0.3, 0.6])

# ── 阶段3: 灯光 ──
print("\n>>> 阶段3: 灯光")
light('MainLight', [0, 0, 800])
for tag, x, y in [('NE', 500, 500), ('NW', -500, 500), ('SE', 500, -500), ('SW', -500, -500)]:
    light(f'Light_{tag}', [x, y, 400])

# ── 阶段4: 视角 + 截图 ──
print("\n>>> 阶段4: 视角 & 截图")
cmd('focus_viewport', {'location': [-800, -800, 600], 'orientation': [-30, 45, 0]})
time.sleep(0.5)
r = cmd('take_screenshot', {'filepath': 'G:/code/unreal-mcp/scene_v5.png'})
if r and r.get('status') == 'success':
    print(f"  ✓ 截图已保存")
else:
    print(f"  截图: {r}")

print("\n" + "=" * 50)
print("完成!")
print("=" * 50)
