"""Launch only the bundled interpreter and speak the v1 local worker protocol."""
import asyncio
import json
import os
from pathlib import Path
import shutil
import tempfile


class LibreOfficeAdapter:
    def __init__(self, program):
        self.program = Path(program)
        self.process = None
        self.profile = None

    def _layout(self):
        python, = self.program.glob("python-core-*/bin/python.exe")
        env = os.environ.copy()
        env.update(PATH=str(self.program) + os.pathsep + env.get("PATH", ""),
                   UNO_PATH=str(self.program), URE_BOOTSTRAP="vnd.sun.star.pathname:" + str(self.program / "fundamental.ini"),
                   PYTHONHOME=str(python.parent.parent), PYTHONPATH=str(self.program))
        return python, env

    async def _start(self):
        python, env = await asyncio.to_thread(self._layout)
        self.profile = Path(await asyncio.to_thread(tempfile.mkdtemp, prefix="modocs-office-"))
        self.process = await asyncio.create_subprocess_exec(
            str(python), "-B", "-s", str(Path(__file__).with_name("worker.py")),
            str(self.program), str(self.profile), cwd=self.program, env=env,
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL, creationflags=0x08000000)

    async def export(self, source, stage):
        try:
            if self.process is None:
                start = asyncio.create_task(self._start())
                try:
                    await asyncio.shield(start)
                except asyncio.CancelledError:
                    await start
                    raise
            request = {"v": 1, "op": "export_pdf", "source": str(source), "stage": str(stage)}
            self.process.stdin.write(json.dumps(request).encode() + b"\n")
            await self.process.stdin.drain()
            response = await self.process.stdout.readline()
            if not response or json.loads(response) != {"v": 1, "ok": True}:
                raise RuntimeError("Office export failed")
        except (Exception, asyncio.CancelledError):
            await self.close()
            raise

    async def close(self):
        if self.process:
            if self.process.returncode is None:
                try:
                    self.process.kill()
                except ProcessLookupError:
                    pass
            await self.process.wait()
            self.process = None
        if self.profile:
            await asyncio.to_thread(shutil.rmtree, self.profile)
            self.profile = None
