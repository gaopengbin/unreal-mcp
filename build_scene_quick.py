import socket, json, time, sys
sys.stdout.reconfigure(encoding='utf-8')

def send(cmd, params={}):
    for attempt in range(3):
        try:
            s = socket.socket()
            s.settimeout(10)
            s.connect(('127.0.0.1', 55557))
            s.sendall(json.dumps({'type': cmd, 'params': params}).encode())
            buf = b''
            while True:
                try:
                    d = s.recv(4096)
                    if not d: break
                    buf += d
                    json.loads(buf); break
                except json.JSONDecodeError: continue
                except: break
            s.close()
            r = json.loads(buf) if buf else None
            if r and r.get('status') == 'success':
                return r
            print(f"  WARN: {cmd} -> {r}")
            time.sleep(0.5)
        except Exception as e:
            print(f"  retry {attempt}: {e}")
            time.sleep(0.5)
    return None

def bp_create(name, mesh_path, loc, scale=[1,1,1]):
    """Create blueprint, add mesh, compile, spawn, scale"""
    send('create_blueprint', {'name': name, 'parent_class': 'Actor'})
    time.sleep(0.15)
    send('add_component_to_blueprint', {
        'blueprint_name': name,
        'component_type': 'StaticMeshComponent',
        'component_name': 'Mesh'
    })
    time.sleep(0.15)
    send('set_static_mesh_properties', {
        'blueprint_name': name,
        'component_name': 'Mesh',
        'static_mesh': mesh_path
    })
    time.sleep(0.15)
    send('compile_blueprint', {'blueprint_name': name})
    time.sleep(0.15)
    inst_name = f"{name}_Inst"
    send('spawn_blueprint_actor', {
        'blueprint_name': name,
        'actor_name': inst_name,
        'location': loc
    })
    time.sleep(0.15)
    if scale != [1,1,1]:
        send('set_actor_transform', {
            'name': inst_name,
            'scale': scale
        })
        time.sleep(0.15)
    print(f"  + {inst_name} at {loc} scale={scale}")
    return inst_name

print("=== Building Exhibition Scene ===")

# Ground
bp_create('BP_Floor', '/Engine/BasicShapes/Plane', [0, 0, 0], [20, 20, 1])

# Back wall
bp_create('BP_Wall_Back', '/Engine/BasicShapes/Cube', [0, -1000, 250], [20, 0.2, 5])

# Left wall
bp_create('BP_Wall_Left', '/Engine/BasicShapes/Cube', [-1000, 0, 250], [0.2, 10, 5])

# Right wall
bp_create('BP_Wall_Right', '/Engine/BasicShapes/Cube', [1000, 0, 250], [0.2, 10, 5])

# Pedestals
for i, x in enumerate([-500, 0, 500]):
    bp_create(f'BP_Pedestal{i}', '/Engine/BasicShapes/Cube', [x, -300, 75], [1.5, 1.5, 1.5])

# Exhibit pieces
bp_create('BP_ExSphere', '/Engine/BasicShapes/Sphere', [-500, -300, 200], [1.2, 1.2, 1.2])
bp_create('BP_ExCube', '/Engine/BasicShapes/Cube', [0, -300, 200], [1, 1, 1.5])
bp_create('BP_ExCylinder', '/Engine/BasicShapes/Cylinder', [500, -300, 200], [1, 1, 2])

# Lights
print("\n--- Lights ---")
for i, (x, z) in enumerate([(-500, 500), (0, 500), (500, 500)]):
    send('spawn_actor', {'type': 'PointLight', 'name': f'ExLight{i}', 'location': [x, -300, z]})
    time.sleep(0.15)
    print(f"  + ExLight{i} at [{x}, -300, {z}]")

# Main overhead light
send('spawn_actor', {'type': 'PointLight', 'name': 'MainLight', 'location': [0, 0, 800]})
time.sleep(0.15)
print("  + MainLight at [0, 0, 800]")

# Focus camera on scene
print("\n--- Camera ---")
send('focus_viewport', {
    'location': [0, 800, 400],
    'orientation': [0, -25, 180]
})
time.sleep(0.5)

# Screenshot
print("\n--- Screenshot ---")
r = send('take_screenshot', {'filepath': 'G:/code/unreal-mcp/exhibition_scene.png'})
if r:
    res = r.get('result', {})
    print(f"  Saved: {res.get('filepath')} ({res.get('width')}x{res.get('height')})")

print("\n=== DONE ===")
