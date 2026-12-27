"""Estimate the monthly cost of a GPU workload on Modal and on always-on servers."""
import heapq
import json
import math
import random
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

PRICES = json.loads((Path(__file__).parent / "prices.json").read_text())
DAYS_PER_MONTH = 365 / 12
SIM_REQUESTS = 300_000  # above this, simulate a slice of every hour at the full request rate
MIN_SLICE = 1 / 6       # never less than 10 minutes of each hour
MAX_REQUESTS = 2_000_000

# Relative traffic for each hour of the day.
SHAPES = {
    "steady": [1] * 24,
    "business": [1, 1, 1, 1, 1, 1, 2, 5, 12, 18, 20, 19, 17, 19, 20, 19, 16, 10, 5, 3, 2, 2, 1, 1],
    "evening": [6, 3, 2, 1, 1, 1, 2, 3, 4, 5, 5, 6, 7, 7, 7, 8, 10, 13, 17, 20, 20, 18, 14, 10],
    "spiky": [0.2] * 9 + [20] + [0.2] * 6 + [20] + [0.2] * 7,
}


@dataclass(frozen=True)
class Workload:
    gpu: str = "A10"
    requests_per_day: float = 5000
    seconds_per_request: float = 2
    concurrency: int = 1
    shape: str = "business"
    cold_start: float = 20
    idle_window: float = 60
    cpu_cores: float = 2
    memory_gib: float = 16
    max_wait: float = 10


def modal_rate(w):
    """Dollars per second for one running container."""
    m = PRICES["modal"]
    return m["gpus"][w.gpu]["sec"] + w.cpu_cores * m["cpu_core_sec"] + w.memory_gib * m["mem_gib_sec"]


@lru_cache(maxsize=4096)
def simulate(requests, seconds, concurrency, shape, cold_start, idle_window, seed=7):
    """Simulate random arrivals. Returns (container seconds per day, share of requests that waited on a boot).

    A request goes to a container with a free slot, then to the most recently used idle
    one, and boots a new container only if neither exists.
    """
    rng = random.Random(seed)
    days = max(1, min(200, math.ceil(5000 / requests)))
    hour_seconds = 3600 * max(MIN_SLICE, min(1, SIM_REQUESTS / requests))
    weights = SHAPES[shape]
    total = sum(weights)
    ends = []        # heap of (finish time, container)
    idle = []        # stack of (idle since, container), oldest at the bottom
    partial = []     # containers that may have a free slot
    started, ready, active = [], [], []
    billed = waited = count = 0

    def finish_until(t):
        while ends and ends[0][0] <= t:
            end, c = heapq.heappop(ends)
            active[c] -= 1
            if active[c] == 0:
                idle.append((end, c))
            else:
                partial.append(c)

    for hour in range(24 * days):
        rate = requests * weights[hour % 24] / total / 3600
        t = hour * hour_seconds
        while True:
            t += rng.expovariate(rate)
            if t >= (hour + 1) * hour_seconds:
                break
            count += 1
            finish_until(t)
            c = None
            while partial:
                p = partial[-1]
                if 0 < active[p] < concurrency:
                    c = p
                    break
                partial.pop()
            if c is None and idle:
                since, last = idle.pop()
                if t - since <= idle_window:
                    c = last
                else:  # everything under it in the stack has been idle even longer
                    for s, old in [*idle, (since, last)]:
                        billed += s + idle_window - started[old]
                    idle.clear()
            if c is None:
                c = len(started)
                started.append(t)
                ready.append(t + cold_start)
                active.append(0)
            if t < ready[c]:
                waited += 1
            active[c] += 1
            if active[c] < concurrency and (not partial or partial[-1] != c):
                partial.append(c)
            heapq.heappush(ends, (max(t, ready[c]) + seconds, c))

    finish_until(math.inf)
    billed += sum(s + idle_window - started[c] for s, c in idle)
    return billed / days * 3600 / hour_seconds, waited / max(count, 1)


def servers_needed(w, requests=None):
    """Smallest fleet where, in the busiest hour, 99% of requests start within max_wait (Erlang C)."""
    requests = w.requests_per_day if requests is None else requests
    weights = SHAPES[w.shape]
    load = requests * max(weights) / sum(weights) / 3600 * w.seconds_per_request
    blocking, slots = 1.0, 0
    while True:
        slots += 1
        blocking = load * blocking / (slots + load * blocking)
        if slots > load and slots % w.concurrency == 0:
            use = load / slots
            queued = blocking / (1 - use + use * blocking)
            if queued * math.exp(-(slots - load) * w.max_wait / w.seconds_per_request) <= 0.01:
                return slots // w.concurrency


def modal_day(w, requests=None):
    """Container seconds per day and cold share at a traffic level."""
    requests = w.requests_per_day if requests is None else requests
    return simulate(requests, w.seconds_per_request, w.concurrency, w.shape, w.cold_start, w.idle_window)


def curve(w, server_hour, points=161, anchors=13):
    """Monthly cost on both sides over a wide range of traffic."""
    top = min(1e6, 20 * 86400 * w.concurrency / w.seconds_per_request)
    top = min(MAX_REQUESTS, max(top, w.requests_per_day * 3))
    low = max(1.0, min(top / 1e4, w.requests_per_day / 3))
    xs = [math.log(low) + (math.log(top) - math.log(low)) * i / (anchors - 1) for i in range(anchors)]
    per_second = modal_rate(w) * DAYS_PER_MONTH
    ys = [math.log(modal_day(w, math.exp(x))[0] * per_second) for x in xs]
    out = []
    for i in range(points):
        pos = i * (anchors - 1) / (points - 1)
        k = min(int(pos), anchors - 2)
        n = math.exp(xs[k] + (xs[k + 1] - xs[k]) * (pos - k))
        modal = math.exp(ys[k] + (ys[k + 1] - ys[k]) * (pos - k))
        server = servers_needed(w, n) * server_hour * 24 * DAYS_PER_MONTH
        out.append({"requests": n, "modal": modal, "server": server})
    return out


def flips(points):
    """Traffic levels where the cheaper side changes."""
    out = []
    for a, b in zip(points, points[1:]):
        if (a["modal"] < a["server"]) != (b["modal"] < b["server"]):
            out.append({"requests": math.sqrt(a["requests"] * b["requests"]),
                        "cheaper_after": "modal" if b["modal"] < b["server"] else "server"})
    return out


@lru_cache(maxsize=512)
def estimate(w):
    offers = [s for s in PRICES["servers"] if s["gpu"] == w.gpu]
    seconds, cold = modal_day(w)
    rate = modal_rate(w)
    count = servers_needed(w)
    month = 24 * DAYS_PER_MONTH
    servers = [{**s, "count": count, "monthly": count * s["hour"] * month} for s in offers]
    servers.sort(key=lambda s: s["monthly"])
    work = w.requests_per_day * w.seconds_per_request / w.concurrency
    points = curve(w, servers[0]["hour"])
    return {
        "modal": {
            "monthly": seconds * rate * DAYS_PER_MONTH,
            "hour": rate * 3600,
            "container_hours": seconds / 3600 * DAYS_PER_MONTH,
            "busy_share": min(1.0, work / seconds),
            "cold_share": cold,
        },
        "servers": servers,
        "server_busy_share": work / (count * 86400),
        "curve": points,
        "flips": flips(points),
        "free_credit": PRICES["modal"]["free_credit_month"],
        "checked": PRICES["checked"],
    }
