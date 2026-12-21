import json
import time

from axm.lexer import lex
from axm.parser import parse
from axm.runtime import Runtime
from engine.World import World


def load_game_config(path="GAME_CONFIG.json"):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def run():
    # --- load config ---
    config = load_game_config()

    world_name = config["WORLD_NAME"]
    world_tick = config.get("WORLD_TICK", 0.01)
    import sys
    cli_files = [a for a in sys.argv[1:] if not a.startswith("--")]
    axm_file = cli_files[0] if cli_files else config["AXM_FILE_TO_RUN"]
    debug = config.get("DEBUG", False)
    deprecation_mode = config.get("DEPRECATION_MODE", "warn")
    
    from axm.deprecation import set_warning_mode 
    set_warning_mode(deprecation_mode)

    # --- create world ---
    world = World(world_name)
    world.debug = debug 
    # Load bounds (Optional)
    world.config = config 
    bounds = config.get("WORLD_BOUNDS")
    if bounds:
        world.bounds = bounds 

    # --- load entities ---
    entities = config.get("WORLD_ENTITY", {})
    for name, data in entities.items():
        role = data.get("ROLE", "ENTITY")
        health = data.get("HEALTH", 100)
        x = data.get("X", 0)
        y = data.get("Y", 0)
        z = data.get("Z", 0)

        world.add_entity(name, role, health, x, y, z)

    runtime = Runtime(world)
    runtime.max_while_iterations = config.get("MAX_WHILE_ITERATIONS", 10000)

    # --- load AXM code ---
    with open(axm_file, "r", encoding="utf-8") as f:
        code = f.read()

    tokens = lex(code)
    if debug:
        print("\n" + "="*20)
        print("TOKENS:")
        print("="*20)
        for i, t in enumerate(tokens):
            print(f"  {i:3d}: {t}")

    ast = parse(tokens)
    if debug:
        print("\n" + "="*20)
        print("AST:")
        print("="*20)
        for i, node in enumerate(ast):
            print(f"  {i:3d}: {node}")

    runtime.load(ast)

    last_time = time.perf_counter()
    
    # --- main loop ---
    while runtime.running:
        now = time.perf_counter()
        dt = min(now - last_time, 0.1)
        last_time = now 
        
        world.tick(dt)
        runtime.tick(dt)
        time.sleep(world_tick)
    
    
    # Flush final world state/events after runtime finishes
    world.tick(0.0)
    
    # Cleanup runtime resources 
    if hasattr(runtime, "shutdown"):
        runtime.shutdown()

if __name__ == "__main__":
    import sys

    # Resolve debug flag: config DEBUG OR --debug in argv
    _argv_debug = '--debug' in sys.argv
    try:
        with open("GAME_CONFIG.json", "r", encoding="utf-8") as _f:
            _cfg_debug = bool(json.load(_f).get("DEBUG", False))
    except Exception:
        _cfg_debug = False
    _show_traceback = _argv_debug or _cfg_debug

    try:
        run()
    except KeyboardInterrupt:
        print("\n[AXIOM] Interrupted by user.")
    except Exception as e:
        print(f"\n[AXIOM] Error: {e}")
        if _show_traceback:
            import traceback
            traceback.print_exc()