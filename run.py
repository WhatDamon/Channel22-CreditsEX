import sys, subprocess, os
from pathlib import Path
from render.runtime import OUT, ROOT, FALLBACK, resolve, check_assets

if __name__ == "__main__":
    args = sys.argv[1:] or ["all"]
    if not set(args) <= set("first final covers preview fonts check all".split()):
        sys.exit("python run.py [first|final|covers|preview|fonts|check|all]")

    if "fonts" in args or "check" in args:
        failures = []
        for role in FALLBACK:
            try:
                print(role, *resolve(role + ".ttf"))
            except FileNotFoundError as err:
                failures.append(str(err))
        if failures:
            sys.exit("\n".join(failures))
    if set(args) & {"first", "final", "preview", "all", "check"}:
        check_assets()
    if not set(args) - {"check", "fonts"}:
        sys.exit(0)
    OUT.mkdir(exist_ok=True, parents=True)

    def run(script, *extra):
        subprocess.check_call(
            [sys.executable, "-B", str(ROOT / "render" / script), *extra],
            env=dict(os.environ, PYTHONPATH=str(ROOT / "render"), PYTHONUTF8="1"),
        )

    if "covers" in args or "all" in args:
        run("cover.py")
    for name in ("first", "final"):
        if "preview" in args:
            run(name + "/broadcast.py", "preview")
        if name in args or "all" in args:
            run(name + "/broadcast.py")
            if name == "final":
                run("final/warning.py")
    print(OUT)
