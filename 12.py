
"""
12.py — Lightweight Async Task Queue (in-process)
Features:
  - Submit coroutine or callables; automatic thread offloading for blocking funcs
  - Retries with exponential backoff & jitter
  - Named queues with concurrency limits
  - Graceful shutdown (drain or cancel)
  - Metrics: completed, failed, retry counts, average duration
Usage:
  python 12.py  (runs a demo)
"""
import asyncio, time, random, inspect, signal, functools
from dataclasses import dataclass, field
from typing import Any, Callable, Dict

@dataclass
class TaskSpec:
    fn: Callable[..., Any]
    args: tuple = field(default_factory=tuple)
    kwargs: dict = field(default_factory=dict)
    retries: int = 3
    base_delay: float = 0.2
    name: str = "default"

class QueueMetrics:
    def __init__(self):
        self.completed = 0
        self.failed = 0
        self.retried = 0
        self.total_duration = 0.0

    def record(self, ok: bool, duration: float, retried: bool = False):
        if ok:
            self.completed += 1
        else:
            self.failed += 1
        if retried:
            self.retried += 1
        self.total_duration += duration

    def snapshot(self):
        total = self.completed + self.failed
        avg = self.total_duration / total if total else 0.0
        return {"completed": self.completed, "failed": self.failed, "retried": self.retried, "avg_ms": round(avg*1000,2)}

class WorkQueue:
    def __init__(self, concurrency: int = 4):
        self.queues: Dict[str, asyncio.Queue] = {}
        self.concurrency: Dict[str, int] = {}
        self.workers: Dict[str, list[asyncio.Task]] = {}
        self.metrics: Dict[str, QueueMetrics] = {}
        self._closing = asyncio.Event()
        self.set_queue("default", concurrency)

    def set_queue(self, name: str, concurrency: int):
        self.queues.setdefault(name, asyncio.Queue())
        self.concurrency[name] = concurrency
        self.metrics.setdefault(name, QueueMetrics())

    async def _run_worker(self, name: str):
        q = self.queues[name]
        m = self.metrics[name]
        while not (self._closing.is_set() and q.empty()):
            try:
                spec: TaskSpec = await asyncio.wait_for(q.get(), timeout=0.2)
            except asyncio.TimeoutError:
                continue
            start = time.perf_counter()
            ok = False
            try:
                ok = await self._execute(spec)
            finally:
                duration = time.perf_counter() - start
                m.record(ok, duration, False)
                q.task_done()

    async def _execute(self, spec: TaskSpec) -> bool:
        tries = 0
        while True:
            try:
                if inspect.iscoroutinefunction(spec.fn):
                    await spec.fn(*spec.args, **spec.kwargs)
                else:
                    loop = asyncio.get_running_loop()
                    func = functools.partial(spec.fn, *spec.args, **spec.kwargs)
                    await loop.run_in_executor(None, func)
                return True
            except Exception:
                tries += 1
                if tries > spec.retries:
                    return False
                delay = spec.base_delay * (2 ** (tries - 1))
                delay += random.uniform(0, delay/2)
                await asyncio.sleep(delay)

    async def start(self):
        for name, conc in self.concurrency.items():
            self.workers[name] = [asyncio.create_task(self._run_worker(name)) for _ in range(conc)]

    async def stop(self, drain: bool = True):
        if drain:
            self._closing.set()
            for name in list(self.queues.keys()):
                await self.queues[name].join()
        for name, ws in self.workers.items():
            for w in ws:
                w.cancel()
        for ws in self.workers.values():
            for w in ws:
                try:
                    await w
                except asyncio.CancelledError:
                    pass

    async def submit(self, spec: TaskSpec):
        self.set_queue(spec.name, self.concurrency.get(spec.name, 1))
        await self.queues[spec.name].put(spec)

    def stats(self) -> Dict[str, dict]:
        return {name: m.snapshot() for name, m in self.metrics.items()}

async def _demo():
    q = WorkQueue(concurrency=3)
    q.set_queue("images", 2)
    await q.start()

    async def coro_task(i):
        await asyncio.sleep(0.05)
        if i % 7 == 0:
            raise RuntimeError("random fail")
        return i*i

    def blocking_task(ms):
        import time as _t
        _t.sleep(ms/1000)

    for i in range(25):
        await q.submit(TaskSpec(fn=coro_task, args=(i,), retries=2, name="default"))
    for ms in [20, 30, 10, 40, 15]:
        await q.submit(TaskSpec(fn=blocking_task, args=(ms,), retries=1, name="images"))

    await asyncio.sleep(2.0)
    await q.stop(drain=True)
    print(q.stats())

def main():
    asyncio.run(_demo())

if __name__ == "__main__":
    main()
