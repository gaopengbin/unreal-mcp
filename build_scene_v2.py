"""Build a visible exhibition room using Blueprint workflow.

Step: Create BPs with mesh components -> set mesh -> compile -> spawn instances.
"""
import socket
import json
import time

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

# ---- Step 0: Clean old scene ----
print('=== Cleaning Previous Scene ===')
old_actors = [
    'Ground', 'Wall_Back', 'Wall_Left', 'Wall_Right',
    'Pedestal_1', 'Pedestal_2', 'Pedestal_3',
    'Display_Sphere', 'Display_Cube', 'Display_Cylinder',
    'Light_Main', 'Light_Spot1', 'Light_Spot2', 'Light_Spot3',
    'ExhibitionCam',
    # Blueprint instances
    'Scene_Ground', 'Scene_WallBack', 'Scene_WallLeft', 'Scene_WallRight',
    'Scene_Pedestal1', 'Scene_Pedestal2', 'Scene_Pedestal3',
    'Scene_Sphere', 'Scene_RotatedCube', 'Scene_Cylinder',
]
for name in old_actors:
    send_cmd('delete_actor', {'name': name})  # silently

# Helper: UE BasicShapes paths
CUBE = '/Engine/BasicShapes/Cube.Cube'
SPHERE = '/Engine/BasicShapes/Sphere.Sphere'
CYLINDER = '/Engine/BasicShapes/Cylinder.Cylinder'
CONE = '/Engine/BasicShapes/Cone.Cone'
PLANE = '/Engine/BasicShapes/Plane.Plane'

# ---- Step 1: Create Blueprint templates ----
print()
print('=== Creating Blueprint Templates ===')

# Define blueprints: name -> (mesh_path, component_name)
blueprints = {
    'BP_CubeShape': (CUBE, 'CubeMesh'),
    'BP_SphereShape': (SPHERE, 'SphereMesh'),
    'BP_CylinderShape': (CYLINDER, 'CylinderMesh'),
    'BP_PlaneShape': (PLANE, 'PlaneMesh'),
}

for bp_name, (mesh_path, comp_name) in blueprints.items():
    print(f'\n--- {bp_name} ---')
    # Create blueprint (ignore if already exists)
    r = send_cmd('create_blueprint', {'name': bp_name, 'parent_class': 'Actor'})
    if r.get('status') == 'error' and 'already exists' in r.get('error', ''):
        print(f'  [SKIP] Already exists')
    else:
        print(f'  [{r.get("status", "?")}] create_blueprint')
    
    # Add mesh component
    cmd('add_component_to_blueprint', {
        'blueprint_name': bp_name,
        'component_type': 'StaticMeshComponent',
        'component_name': comp_name,
    })
    
    # Set the static mesh
    cmd('set_static_mesh_properties', {
        'blueprint_name': bp_name,
        'component_name': comp_name,
        'static_mesh': mesh_path,
    })
    
    # Compile
    cmd('compile_blueprint', {'blueprint_name': bp_name})

# ---- Step 2: Build the Exhibition Room ----
print()
print('=== Spawning Scene Actors ===')

# Ground (large plane)
print('\n--- Ground ---')
cmd('spawn_blueprint_actor', {
    'blueprint_name': 'BP_CubeShape', 'actor_name': 'Scene_Ground',
    'location': [0, 0, -25]
})
cmd('set_actor_transform', {
    'name': 'Scene_Ground',
    'location': [0, 0, -25], 'scale': [20, 20, 0.5]
})

# Back wall
print('\n--- Walls ---')
cmd('spawn_blueprint_actor', {
    'blueprint_name': 'BP_CubeShape', 'actor_name': 'Scene_WallBack',
    'location': [0, -600, 250]
})
cmd('set_actor_transform', {
    'name': 'Scene_WallBack',
    'location': [0, -600, 250], 'scale': [20, 0.3, 5]
})

# Left wall
cmd('spawn_blueprint_actor', {
    'blueprint_name': 'BP_CubeShape', 'actor_name': 'Scene_WallLeft',
    'location': [-1000, 0, 250]
})
cmd('set_actor_transform', {
    'name': 'Scene_WallLeft',
    'location': [-1000, 0, 250], 'scale': [0.3, 12, 5]
})

# Right wall
cmd('spawn_blueprint_actor', {
    'blueprint_name': 'BP_CubeShape', 'actor_name': 'Scene_WallRight',
    'location': [1000, 0, 250]
})
cmd('set_actor_transform', {
    'name': 'Scene_WallRight',
    'location': [1000, 0, 250], 'scale': [0.3, 12, 5]
})

# Pedestals
print('\n--- Pedestals ---')
positions = [(-400, -300), (0, -300), (400, -300)]
for i, (x, y) in enumerate(positions, 1):
    name = f'Scene_Pedestal{i}'
    cmd('spawn_blueprint_actor', {
        'blueprint_name': 'BP_CubeShape', 'actor_name': name,
        'location': [x, y, 50]
    })
    cmd('set_actor_transform', {
        'name': name,
        'location': [x, y, 50], 'scale': [2, 2, 1]
    })

# Display objects
print('\n--- Display Objects ---')
cmd('spawn_blueprint_actor', {
    'blueprint_name': 'BP_SphereShape', 'actor_name': 'Scene_Sphere',
    'location': [-400, -300, 160]
})
cmd('set_actor_transform', {
    'name': 'Scene_Sphere',
    'location': [-400, -300, 160], 'scale': [1.2, 1.2, 1.2]
})

cmd('spawn_blueprint_actor', {
    'blueprint_name': 'BP_CubeShape', 'actor_name': 'Scene_RotatedCube',
    'location': [0, -300, 160]
})
cmd('set_actor_transform', {
    'name': 'Scene_RotatedCube',
    'location': [0, -300, 160],
    'rotation': [0, 45, 35],
    'scale': [1, 1, 1]
})

cmd('spawn_blueprint_actor', {
    'blueprint_name': 'BP_CylinderShape', 'actor_name': 'Scene_Cylinder',
    'location': [400, -300, 160]
})
cmd('set_actor_transform', {
    'name': 'Scene_Cylinder',
    'location': [400, -300, 160], 'scale': [0.8, 0.8, 1.5]
})

# Lighting
print('\n--- Lighting ---')
lights = [
    ('MainLight', [0, 200, 600]),
    ('SpotLeft', [-400, -300, 350]),
    ('SpotCenter', [0, -300, 350]),
    ('SpotRight', [400, -300, 350]),
]
for name, loc in lights:
    cmd('spawn_actor', {'type': 'PointLight', 'name': name, 'location': loc})

# Camera
print('\n--- Camera ---')
cmd('spawn_actor', {'type': 'CameraActor', 'name': 'ViewCam', 'location': [0, 800, 350]})
cmd('set_actor_transform', {
    'name': 'ViewCam',
    'location': [0, 800, 350],
    'rotation': [-15, 180, 0]
})

# Focus
print('\n--- Focus ---')
cmd('focus_viewport', {'target': 'Scene_RotatedCube'})

# Screenshot
print('\n--- Screenshot ---')
cmd('take_screenshot', {'filepath': 'G:/code/unreal-mcp/scene_result.png'})

print()
print('=== Exhibition Room Complete! ===')
