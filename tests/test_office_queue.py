"""Scheduler fault injection complements the real Windows UNO smoke test."""
import asyncio
from pathlib import Path
import sys
import tempfile
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src/foundation"))
from office_queue import OfficeQueue


class ControlledAdapter:
    def __init__(self):
        self.entered = asyncio.Event()
        self.release = asyncio.Event()
        self.closed = False

    async def export(self, snapshot, stage):
        stage.write_bytes(b"%PDF-test")
        self.entered.set()
        await self.release.wait()

    async def close(self):
        self.closed = True


class OfficeQueueTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dir = Path(temp.name)
        self.source = ROOT / "tests/fixtures/windows-engine/writer.docx"
        self.target = self.dir / "out.pdf"
        self.adapter = ControlledAdapter()
        self.queue = OfficeQueue(self.adapter, capacity=1)
        self.addAsyncCleanup(self.queue.close)

    async def active(self):
        job = self.queue.export_pdf(self.source, self.target)
        await asyncio.wait_for(self.adapter.entered.wait(), 3)
        return job

    async def test_overload_cancel_queued_and_active(self):
        first = await self.active()
        second = self.queue.export_pdf(self.source, self.target)
        with self.assertRaises(asyncio.QueueFull):
            self.queue.export_pdf(self.source, self.target)
        for job in (second, first):
            self.assertTrue(job.cancel())
            with self.assertRaises(asyncio.CancelledError):
                await job.result()
        self.assertEqual(list(self.dir.iterdir()), [])

    async def test_cancelled_waiter_releases_capacity_while_worker_is_busy(self):
        active = await self.active()
        discarded = self.dir / "discarded.pdf"
        queued = self.queue.export_pdf(self.source, discarded)
        self.assertTrue(queued.cancel())
        with self.assertRaises(asyncio.CancelledError):
            await queued.result()

        replacement = self.queue.export_pdf(self.source, self.dir / "replacement.pdf")
        with self.assertRaises(asyncio.QueueFull):
            self.queue.export_pdf(self.source, discarded)
        self.adapter.release.set()
        self.assertEqual(await active.result(), self.target)
        self.assertEqual(await replacement.result(), replacement.destination)
        self.assertFalse(discarded.exists())

    async def test_conflict_during_export_preserves_winner(self):
        job = await self.active()
        self.target.write_bytes(b"existing")
        self.adapter.release.set()
        with self.assertRaises(FileExistsError):
            await job.result()
        self.assertEqual(self.target.read_bytes(), b"existing")
        self.assertEqual(list(self.dir.iterdir()), [self.target])

    async def test_close_stops_jobs_and_rejects_new_work(self):
        job = await self.active()
        await asyncio.gather(self.queue.close(), self.queue.close())
        self.assertTrue(self.adapter.closed)
        self.assertEqual(job.state, "cancelled")
        with self.assertRaises(RuntimeError):
            self.queue.export_pdf(self.source, self.target)
        self.assertEqual(list(self.dir.iterdir()), [])

    async def test_timeout_discards_staged_output(self):
        queue = OfficeQueue(self.adapter, timeout=0.05)
        self.addAsyncCleanup(queue.close)
        job = queue.export_pdf(self.source, self.target)
        with self.assertRaises(TimeoutError):
            await job.result()
        self.assertEqual(job.state, "failed")
        self.assertEqual(list(self.dir.iterdir()), [])

    async def test_external_relationship_rejected_before_worker(self):
        source = self.dir / "external.docx"
        with ZipFile(source, "w") as package:
            package.writestr("word/document.xml", "<root/>")
            package.writestr("[Content_Types].xml", "<root/>")
            package.writestr("_rels/.rels", '<Relationships><Relationship TargetMode="External"/></Relationships>')
        with self.assertRaisesRegex(ValueError, "External"):
            await self.queue.export_pdf(source, self.target).result()
        self.assertFalse(self.adapter.entered.is_set())
        self.assertEqual(list(self.dir.iterdir()), [source])
