"""Real Windows fixture export, independent PDF inspection and raw timings."""
import asyncio
import hashlib
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "src/foundation"), str(Path(__file__).resolve().parent)]
from adapter import LibreOfficeAdapter
from office_queue import OfficeQueue
from pypdf import PdfReader


async def smoke(program, evidence):
    fixtures = ROOT / "tests/fixtures/windows-engine"
    evidence.mkdir()
    adapter = LibreOfficeAdapter(program)
    queue = OfficeQueue(adapter)
    assert adapter.process is None
    samples = []
    pid = None
    try:
        for name, marker in [("writer.docx", "Original Windows document"), ("calc.xlsx", "Keep this sheet label"),
                             ("impress.pptx", "Original slide")]:
            source = fixtures / name
            before = hashlib.sha256(source.read_bytes()).hexdigest()
            target = evidence / (source.stem + ".pdf")
            start = time.perf_counter_ns()
            job = queue.export_pdf(source, target)
            submit_ms = (time.perf_counter_ns() - start) / 1e6
            await job.result()
            assert job.state == "completed" and adapter.process.returncode is None
            if pid is None:
                pid = adapter.process.pid
            assert pid == adapter.process.pid
            reader = PdfReader(target, strict=True)
            text = " ".join(page.extract_text() for page in reader.pages)
            assert "".join(marker.split()) in "".join(text.split()), name
            assert hashlib.sha256(source.read_bytes()).hexdigest() == before
            samples.append(dict(format=source.suffix, submit_ms=submit_ms, **job.timings_ms,
                                worker_pid=pid, pages=len(reader.pages), input_sha256=before,
                                output_sha256=hashlib.sha256(target.read_bytes()).hexdigest()))
        process = adapter.process
        profile = adapter.profile
        # Submit and cancel without yielding. No engine call or output may occur.
        queued = queue.export_pdf(fixtures / "calc.xlsx", evidence / "cancelled.pdf")
        assert queued.cancel()
        assert not (evidence / "cancelled.pdf").exists()
    finally:
        await queue.close()
    assert process.returncode is not None and not profile.exists()
    assert not list(evidence.glob(".modocs-*"))
    report = json.dumps(samples, indent=2)
    (evidence / "export-samples.json").write_text(report)
    print(report)


if __name__ == "__main__":
    asyncio.run(smoke(Path(sys.argv[1]), Path(sys.argv[2])))
