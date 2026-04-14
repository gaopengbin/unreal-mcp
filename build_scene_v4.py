"""
场景构建脚本 v4 - 使用持久 TCP 连接，避免服务器连接阻塞问题
"""
import socket
import json
import sys
import time
import math

HOST = '127.0.0.1'
PORT = 55557

class MCPConnection:
    """持久 TCP 连接到 UE MCP 服务器"""
    
    def __init__(self):
        self.sock = None
    
    def connect(self):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.settimeout(30)
        self.sock.connect((HOST, PORT))
        print(f"[TCP] Connected to {HOST}:{PORT}")
    
    def send(self, cmd, params=None):
        if params is None:
            params = {}
        if not self.sock:
            self.connect()
        
        payload = json.dumps({'type': cmd, 'params': params})
        self.sock.sendall(payload.encode() + b'\n')
        
        # 读取响应，用花括号计数检测 JSON 结束
        data = b''
        brace_depth = 0
        started = False
        try:
            while True:
                chunk = self.sock.recv(4096)
                if not chunk:
                    # 服务器关闭了连接
                    self.sock = None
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
        except StopIteration:
            pass
        except socket.timeout:
            print("  (timeout)")
        
        text = data.decode('utf-8-sig').strip().replace('\r\n', '\n').replace('\t', '  ')
        if not text:
            return {"status": "error", "error": "empty response"}
        try:
            return json.loads(text)
        except json.JSONDecodeError as e:
            print(f"  JSON error: {e}, raw: {text[:200]}")
            return {"status": "error", "error": str(e)}
    
    def close(self):
        if self.sock:
            self.sock.close()
            self.sock = None

conn = MCPConnection()

def ok(result, step_name):
    status = result.get('status', 'unknown')
    if status == 'success':
        print(f"  ✓ {step_name}")
        return True
    err = result.get('error', 'unknown')
    if 'already exists' in str(err):
        print(f"  ✓ {step_name} (exists)")
        return True
    print(f"  ✗ {step_name}: {err}")
    return False

def create_bp(name, mesh):
    print(f"\n[BP] {name}")
    if not ok(conn.send('create_blueprint', {'name': name, 'parent_class': 'Actor'}), 'create'):
        return False
    if not ok(conn.send('add_component_to_blueprint', {'blueprint_name': name, 'component_type': 'StaticMesh', 'component_name': 'Mesh'}), 'component'):
        return False
    if not ok(conn.send('set_static_mesh_properties', {'blueprint_name': name, 'component_name': 'Mesh', 'static_mesh': mesh}), 'mesh'):
        return False
    if not ok(conn.send('compile_blueprint', {'blueprint_name': name}), 'compile'):
        return False
    return True

def spawn(bp, name, loc, rot=None, scale=None):
    params = {'blueprint_name': bp, 'actor_name': name, 'location': {'x': loc[0], 'y': loc[1], 'z': loc[2]}}
    if rot:
        params['rotation'] = {'pitch': rot[0], 'yaw': rot[1], 'roll': rot[2]}
    r = conn.send('spawn_blueprint_actor', params)
    spawned = ok(r, f'spawn {name}')
    if spawned and scale:
        conn.send('set_actor_transform', {'actor_name': name, 'scale': {'x': scale[0], 'y': scale[1], 'z': scale[2]}})
    return spawned

def light(name, loc):
    r = conn.send('spawn_actor', {'actor_name': name, 'actor_class': 'PointLight', 'location': {'x': loc[0], 'y': loc[1], 'z': loc[2]}})
    return ok(r, f'light {name}')

# ==================== 开始 ====================
print("=" * 50)
print("场景构建 v4 (持久连接)")
print("=" * 50)

conn.connect()

# 阶段1: 蓝图模板
print("\n>>> 创建蓝图模板")
shapes = {
    'BP_Ground':   '/Engine/BasicShapes/Plane',
    'BP_Cube':     '/Engine/BasicShapes/Cube',
    'BP_Sphere':   '/Engine/BasicShapes/Sphere',
    'BP_Cylinder': '/Engine/BasicShapes/Cylinder',
    'BP_Cone':     '/Engine/BasicShapes/Cone',
}
for name, mesh in shapes.items():
    create_bp(name, mesh)

# 阶段2: 生成场景
print("\n>>> 生成场景对象")

# 地面
spawn('BP_Ground', 'Ground', [0, 0, 0], scale=[20, 20, 1])

# 中央平台
spawn('BP_Cube', 'Platform', [0, 0, 50], scale=[3, 3, 0.5])

# 四角塔楼
for tag, x, y in [('NE', 500, 500), ('NW', -500, 500), ('SE', 500, -500), ('SW', -500, -500)]:
    spawn('BP_Cube', f'Tower_{tag}', [x, y, 150], scale=[1.5, 1.5, 3])
    spawn('BP_Sphere', f'Orb_{tag}', [x, y, 350], scale=[0.8, 0.8, 0.8])

# 柱廊
for i in range(5):
    x = -400 + i * 200
    spawn('BP_Cylinder', f'PillarL{i}', [x, 250, 100], scale=[0.5, 0.5, 2])
    spawn('BP_Cylinder', f'PillarR{i}', [x, -250, 100], scale=[0.5, 0.5, 2])

# 中央锥体
spawn('BP_Cone', 'CenterCone', [0, 0, 120], scale=[1.5, 1.5, 2])

# 环形围栏
for i in range(8):
    a = i * math.pi / 4
    spawn('BP_Cube', f'Post{i}', [300*math.cos(a), 300*math.sin(a), 30], scale=[0.3, 0.3, 0.6])

# 阶段3: 灯光
print("\n>>> 灯光")
light('MainLight', [0, 0, 800])
for tag, x, y in [('NE', 500, 500), ('NW', -500, 500), ('SE', 500, -500), ('SW', -500, -500)]:
    light(f'Light_{tag}', [x, y, 400])

# 阶段4: 视角 + 截图
print("\n>>> 视角 & 截图")
conn.send('focus_viewport', {'location': {'x': -800, 'y': -800, 'z': 600}, 'rotation': {'pitch': -30, 'yaw': 45, 'roll': 0}})
conn.send('take_screenshot', {'filename': 'scene_v4'})

conn.close()
print("\n" + "=" * 50)
print("完成！")
print("=" * 50)
