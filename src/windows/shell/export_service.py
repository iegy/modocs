"""Serve saved-file conversions separately from the visible editor."""
import asyncio
import json
from pathlib import Path
import sys

from adapter import LibreOfficeAdapter
from office_queue import OfficeQueue
from worker import contain_process_tree


def send(**fields):
    print(json.dumps(fields), flush=True)


async def main(program):
    contain_process_tree()
    queue = OfficeQueue(LibreOfficeAdapter(program), capacity=1)
    current = watcher = None

    async def report(job):
        try:
            await job.result()
            state = "completed"
        except asyncio.CancelledError:
            state = "cancelled"
        except Exception:
            state = "failed"
        send(event=state, tab=0)

    try:
        while line := await asyncio.to_thread(sys.stdin.buffer.readline):
            try:
                request = json.loads(line)
                if request["cmd"] == "export":
                    if watcher is not None and not watcher.done():
                        raise ValueError("Busy")
                    current = queue.export_pdf(request["source"], request["destination"])
                    watcher = asyncio.create_task(report(current))
                elif request["cmd"] == "cancel":
                    if current is not None:
                        current.cancel()
                else:
                    raise ValueError("Unknown operation")
                send(ok=True)
            except Exception as error:
                send(ok=False, error=type(error).__name__)
    finally:
        await queue.close()
        if watcher is not None:
            await watcher


if __name__ == "__main__":
    asyncio.run(main(Path(sys.argv[1])))
