import pathlib, shutil, subprocess, sys, tempfile, time
app, source = map(pathlib.Path, sys.argv[1:])
program = app / "runtime/program"
def run(profile, sources, name="soffice.com", seed=None, more=()):
    out = pathlib.Path(tempfile.mkdtemp())
    if seed: shutil.copytree(seed, profile, dirs_exist_ok=True)
    t = time.time()
    subprocess.run([str(program / name), "-env:UserInstallation=" + profile.resolve().as_uri(), "--headless", "--norestore", "--nolockcheck", "--nofirststartwizard", *more, "--convert-to", "pdf:writer_pdf_Export", "--outdir", str(out), *map(str, sources)], cwd=program, timeout=300)
    return round(time.time() - t, 2), len(list(out.iterdir()))
def fresh(): return pathlib.Path(tempfile.mkdtemp()) / "p"
print("fresh", [run(fresh(), [source]) for _ in range(5)], flush=True)
one = fresh(); print("reused", [run(one, [source]) for _ in range(6)], flush=True)
print("reused soffice.bin", [run(one, [source], "soffice.bin") for _ in range(4)], flush=True)
print("reused no opencl, no extension sync", [run(one, [source], more=("--safe-mode",)) for _ in range(1)] if False else "", flush=True)
cache = next((p for p in (app / "controller").glob("office-cache*")), None); print("cache", cache, [p.name for p in cache.iterdir()] if cache else "")
if cache: print("seeded", [run(fresh(), [source], seed=cache) for _ in range(4)], flush=True)
many = []
for n in range(10):
    c = pathlib.Path(tempfile.gettempdir()) / f"doc{n}.docx"; shutil.copy(source, c); many.append(c)
print("ten in one", run(one, many), flush=True)
size = sum(p.stat().st_size for p in one.rglob("*") if p.is_file()); print("profile", round(size / 1e6, 1), "MB", sorted(((p.stat().st_size, str(p.relative_to(one))) for p in one.rglob("*") if p.is_file()), reverse=True)[:8])
