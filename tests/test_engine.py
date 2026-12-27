import dataclasses

import pytest

from gpucost.engine import DAYS_PER_MONTH, PRICES, SHAPES, Workload, estimate, modal_rate, servers_needed, simulate


def test_rate_matches_hand_math():
    w = Workload(gpu="H100", cpu_cores=2, memory_gib=16)
    assert modal_rate(w) * 3600 == pytest.approx((0.001192 + 2 * 0.0000131 + 16 * 0.00000222) * 3600)


def test_rare_requests_each_pay_for_boot_work_and_idle():
    # 2 a day almost never overlap, so each bills cold start + work + idle window
    seconds, cold = simulate(2, 5, 1, "steady", 20, 60)
    assert seconds == pytest.approx(2 * 85, rel=0.12)
    assert cold > 0.98


def test_no_overhead_bills_only_the_work():
    seconds, _ = simulate(5000, 2, 1, "steady", 0, 0)
    assert seconds == pytest.approx(5000 * 2, rel=0.03)


def test_billed_time_never_below_work():
    for shape in SHAPES:
        seconds, _ = simulate(3000, 4, 1, shape, 10, 60)
        assert seconds > 3000 * 4 * 0.95


def test_longer_idle_window_costs_more_and_cuts_cold_starts():
    short, long = simulate(3000, 2, 1, "steady", 20, 10), simulate(3000, 2, 1, "steady", 20, 300)
    assert long[0] > short[0] and long[1] < short[1]


def test_sharing_a_container_is_cheaper():
    assert simulate(20000, 4, 8, "steady", 20, 60)[0] < simulate(20000, 4, 1, "steady", 20, 60)[0]


def test_servers_match_published_erlang_c():
    w = Workload(shape="steady", requests_per_day=10 * 86400, seconds_per_request=1, max_wait=0)

    def waiting(load, m):
        term, total = 1.0, 1.0
        for k in range(1, m):
            term *= load / k
            total += term
        last = term * load / m * m / (m - load)
        return last / (total + last)

    m = servers_needed(w)
    assert waiting(10, m) <= 0.01 < waiting(10, m - 1)


def test_servers_grow_with_traffic_and_cover_the_peak():
    counts = [servers_needed(Workload(requests_per_day=n)) for n in (10, 1000, 50000, 500000)]
    assert counts == sorted(counts) and counts[0] == 1


def test_low_traffic_modal_wins_and_steady_heavy_traffic_does_not():
    low = estimate(Workload(gpu="L40S", requests_per_day=100))
    assert low["modal"]["monthly"] < low["servers"][0]["monthly"]
    high = estimate(Workload(gpu="L40S", shape="steady", requests_per_day=400000))
    assert high["modal"]["monthly"] > high["servers"][0]["monthly"]


def test_every_gpu_has_a_server_price_with_a_source():
    for gpu in PRICES["modal"]["gpus"]:
        offers = [s for s in PRICES["servers"] if s["gpu"] == gpu]
        assert offers and all(s["source"].startswith("https://") for s in offers)
        r = estimate(dataclasses.replace(Workload(), gpu=gpu))
        assert r["servers"][0]["monthly"] == pytest.approx(
            r["servers"][0]["count"] * r["servers"][0]["hour"] * 24 * DAYS_PER_MONTH)


def test_simulating_a_slice_of_each_hour_matches_the_full_day(monkeypatch):
    # guards against the old shortcut that overcharged busy workloads by 2x
    from gpucost import engine
    args = (900000, 2, 1, "business", 20, 60)
    sliced = engine.simulate.__wrapped__(*args)[0]
    monkeypatch.setattr(engine, "SIM_REQUESTS", 10**9)
    full = engine.simulate.__wrapped__(*args)[0]
    assert sliced == pytest.approx(full, rel=0.06)


def test_containers_get_busier_as_traffic_grows():
    busy = [n * 2 / simulate(n, 2, 1, "steady", 20, 60)[0] for n in (5000, 50000, 500000, 3000000)]
    assert busy == sorted(busy) and busy[-1] > 0.6


def test_accepting_a_wait_needs_fewer_servers():
    strict = Workload(gpu="A10", max_wait=0)
    assert servers_needed(dataclasses.replace(strict, max_wait=10)) < servers_needed(strict)
