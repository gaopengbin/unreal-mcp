"""Build an exhibition room scene in UE via MCP TCP commands."""
import socket
import json

def send_cmd(cmd_type, params=None):
    s = socket.socket()
    s.settimeout(15)
    s.connect(('127.0.0.1', 55557))
    msg = json.dumps({'type': cmd_type, 'params': params or {}}) + '\n'
    s.send(msg.encode())
    data = b''
    while True:
        try:
            chunk = s.recv(16384)
            if not chunk:
                break
            data += chunk
            try:
                json.loads(data.decode())
                break
            except json.JSONDecodeError:
                continue
        except socket.timeout:
            break
    s.close()
    return json.loads(data.decode())

def cmd(name, params=None):
    r = send_cmd(name, params)
    status = r.get('status', 'unknown')
    if status == 'error':
        err = r.get('error', 'unknown')
        print(f'  [FAIL] {name}: {err}')
    else:
        print(f'  [OK]   {name}')
    return r

# Clean old test objects
print('=== Cleaning old test objects ===')
for obj in ['MCP_TestCube', 'MCP_TestLight', 'MCP_BPInstance']:
    cmd('delete_actor', {'name': obj})

print()
print('=== Building Scene: Mini Exhibition Room ===')
print()

# Ground plane (large flat cube)
print('--- Ground ---')
cmd('create_actor', {'type': 'StaticMeshActor', 'name': 'Ground', 'location': [0, 0, -10]})
cmd('set_actor_transform', {'name': 'Ground', 'location': [0, 0, -10], 'scale': [15, 15, 0.2]})

# Walls
print('--- Walls ---')
cmd('create_actor', {'type': 'StaticMeshActor', 'name': 'Wall_Back', 'location': [0, -500, 200]})
cmd('set_actor_transform', {'name': 'Wall_Back', 'location': [0, -500, 200], 'scale': [10, 0.2, 4]})

cmd('create_actor', {'type': 'StaticMeshActor', 'name': 'Wall_Left', 'location': [-500, 0, 200]})
cmd('set_actor_transform', {'name': 'Wall_Left', 'location': [-500, 0, 200], 'scale': [0.2, 10, 4]})

cmd('create_actor', {'type': 'StaticMeshActor', 'name': 'Wall_Right', 'location': [500, 0, 200]})
cmd('set_actor_transform', {'name': 'Wall_Right', 'location': [500, 0, 200], 'scale': [0.2, 10, 4]})

# Pedestals
print('--- Pedestals ---')
positions = [(-200, -200), (0, -200), (200, -200)]
for i, (x, y) in enumerate(positions, 1):
    name = f'Pedestal_{i}'
    cmd('create_actor', {'type': 'StaticMeshActor', 'name': name, 'location': [x, y, 50]})
    cmd('set_actor_transform', {'name': name, 'location': [x, y, 50], 'scale': [1.5, 1.5, 1]})

# Display objects on pedestals
print('--- Display Objects ---')
cmd('create_actor', {'type': 'StaticMeshActor', 'name': 'Display_Sphere', 'location': [-200, -200, 150]})
cmd('set_actor_transform', {'name': 'Display_Sphere', 'location': [-200, -200, 150], 'scale': [0.8, 0.8, 0.8]})

cmd('create_actor', {'type': 'StaticMeshActor', 'name': 'Display_Cube', 'location': [0, -200, 150]})
cmd('set_actor_transform', {'name': 'Display_Cube', 'location': [0, -200, 150], 'rotation': [0, 45, 0], 'scale': [0.8, 0.8, 0.8]})

cmd('create_actor', {'type': 'StaticMeshActor', 'name': 'Display_Cylinder', 'location': [200, -200, 150]})
cmd('set_actor_transform', {'name': 'Display_Cylinder', 'location': [200, -200, 150], 'scale': [0.6, 0.6, 1.2]})

# Lighting setup
print('--- Lighting ---')
lights = [
    ('Light_Main', [0, 0, 500]),
    ('Light_Spot1', [-200, -200, 300]),
    ('Light_Spot2', [0, -200, 300]),
    ('Light_Spot3', [200, -200, 300]),
]
for name, loc in lights:
    cmd('spawn_actor', {'type': 'PointLight', 'name': name, 'location': loc})

# Camera looking at the exhibition
print('--- Camera ---')
cmd('spawn_actor', {'type': 'CameraActor', 'name': 'ExhibitionCam', 'location': [0, 500, 300]})
cmd('set_actor_transform', {
    'name': 'ExhibitionCam',
    'location': [0, 500, 300],
    'rotation': [-20, 180, 0]
})

# Focus viewport
print('--- Focus ---')
cmd('focus_viewport', {'target': 'Display_Cube'})

print()
print('=== Scene Build Complete! ===')
print('Open UE editor viewport to see the Mini Exhibition Room.')
