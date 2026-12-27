"""Qt Test uses the application's real widgets, event loop and network adapter."""
import json
import os
import subprocess
import time
from pathlib import Path


def driver(run, mode, *, screen=None, ratio=None, inputs=None, on_event=None):
    root = Path(__file__).resolve().parents[1]
    target = root / getattr(run, "gui_build", "build/verification/swarm/gui") / "bin/Release/LibraryClient.exe"
    output = run.folder / (mode if not screen else f"{screen[0]}_{ratio:.2f}")
    output.mkdir()
    options = dict(output=str(output), mode=mode, admin=run.inputs["demo.admin"],
                   reader=run.inputs["0001"], chinese=run.inputs["读者乙"])
    if inputs:
        options.update(inputs)
    env = os.environ.copy()
    for name in ("QT_SCALE_FACTOR", "QT_SCREEN_SCALE_FACTORS", "QT_QPA_PLATFORM_PLUGIN_PATH",
                 "QT_PLUGIN_PATH", "QT_STYLE_OVERRIDE"):
        env.pop(name, None)
    env["QT_QPA_PLATFORM"] = "windows"
    if screen:
        options.update(width=screen[0], height=screen[1], scale=ratio)
        # 保留 Windows 中文字体与平台插件，根据首次运行测得的屏幕 DPR 折算 Qt 缩放倍率。
        native_log = (run.folder / "flow/ui.txt").read_text(encoding="utf8").splitlines()
        native_dpr = float(next(line for line in native_log if line.startswith("DPR ")).split()[1])
        env["QT_SCALE_FACTOR"] = str(ratio / native_dpr)
    log = output / "ui.txt"
    controls = set()
    with (output / "qt.txt").open("wb") as err:
        client = subprocess.Popen([target, "--ui-test", "--port", str(run.port)], stdin=subprocess.PIPE,
                                  stdout=subprocess.DEVNULL, stderr=err, env=env)
        try:
            client.stdin.write(json.dumps(options, ensure_ascii=False).encode())
            client.stdin.close()
            deadline = time.monotonic() + 115
            while client.poll() is None and time.monotonic() < deadline:
                time.sleep(.09)
                if (mode not in ("flow", "shutdown_offline") and not on_event) or not log.exists():
                    continue
                for line in log.read_text(encoding="utf8").splitlines():
                    if line.startswith("WAIT ") and line not in controls:
                        controls.add(line)
                        event = line[5:]
                        if on_event:
                            on_event(event, output)
                        else:
                            run.stop()
                            if event != "offline":
                                run.start(bad=event == "bad_database")
                        (output / (event + ".ready")).touch()
            lines = log.read_text(encoding="utf8").splitlines() if log.exists() else []
            if client.poll() != 0 or f"PASS {mode}" not in lines:
                raise AssertionError(f"GUI {output.name} exit={client.poll()} see ui.txt and qt.txt")
        finally:
            if client.poll() is None:
                client.kill()
            client.wait(timeout=10)
    if mode.startswith("shutdown"):
        _, ms, ticks = next(s for s in lines if s.startswith("QUIT ")).split()
        if not 0 <= int(ms) < 2050:
            raise AssertionError("unbounded shutdown")
        if mode == "shutdown_delayed" and (int(ms) < 1250 or int(ticks) < 18):
            raise AssertionError("did not exercise bounded asynchronous close")
        run.passed(f"Qt Test {mode} close ms={ms} ticks={ticks}")
    else:
        run.passed("Qt Test " + output.name)


def exercise_gui(run, *, shutdown_only=False):
    run.stop()
    run.start(clock=True)
    log = run.folder / f"server_{run.count}.txt"
    for i, mode in enumerate(("shutdown_normal", "shutdown_delayed"), 1):
        run.set_mode("normal" if i == 1 else "slowLogout")
        driver(run, mode)
        if log.read_text(encoding="utf8").count("Observed logout and revoked session") != i:
            raise AssertionError("no proof of server-side revocation")
    run.set_mode("normal")
    driver(run, "shutdown_offline")
    run.start()
    if shutdown_only:
        return
    driver(run, "capture_guard")
    driver(run, "flow")
    for resolution in ((1366, 768), (1920, 1080)):
        for scale in (1.0, 1.25, 1.5):
            driver(run, "layout", screen=resolution, ratio=scale)
    run.stop()
    run.start(clock=True)
    for state, mode in [("short", "expiry"), ("slowLogout", "late"),
                        ("slowLogin", "close"), ("slowLogin", "timeout")]:
        run.set_mode(state)
        driver(run, mode)
    run.stop()
    run.start()
