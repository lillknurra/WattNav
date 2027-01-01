"""Deterministic, read-only EV energy allocation for complete future quarters.

Lexicographic objectives: maximize finish-by energy, then ASAP energy, then
economic energy. Among allocations with those energy totals, minimize the
energy-weighted quarter index for ASAP goals, then market cost. Earlier flow
phases may be rerouted by later phases, but their aggregate delivery cannot
decrease. Individual deficits remain explicit.

This is an advisory fluid-energy model, not an electrical controller.
The user-provided site budget is an assumed AC power limit, not a phase
current calculation, charger command or measurement of available power.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import heapq
from math import fsum
from types import MappingProxyType
from typing import Mapping

from .model import finite, nonempty, utc
from .validation import PriceHorizon

MAX_JOBS = 16
MAX_SLOTS = 288
MAX_POWER_KW = 1000.0
MAX_ENERGY_KWH = 10000.0
MAX_ABS_PRICE = 10000.0
_EPS = 1e-9


@dataclass(frozen=True, slots=True)
class EVJob:
    alias: str
    required_kwh: float | None
    deadline: datetime
    max_kw: float
    required: bool = True
    strategy: str | None = None

    def __post_init__(self):
        nonempty(self.alias)
        if len(self.alias) > 200:
            raise ValueError("EV alias too long")
        strategy = self.strategy
        if strategy is None:
            strategy = "finish_by" if self.required else "economic"
        if strategy not in {"economic", "finish_by", "asap"}:
            raise ValueError("Unknown EV charging strategy")
        object.__setattr__(self, "strategy", strategy)
        if self.required_kwh is not None:
            object.__setattr__(self, "required_kwh", finite(self.required_kwh))
        object.__setattr__(self, "max_kw", finite(self.max_kw))
        if self.required_kwh is None and (self.required or strategy != "asap"):
            raise ValueError("Only flexible ASAP jobs may have unknown energy")
        if self.required_kwh is not None and not 0 <= self.required_kwh <= MAX_ENERGY_KWH:
            raise ValueError("Energy requirement outside supported range")
        if not 0 < self.max_kw <= MAX_POWER_KW:
            raise ValueError("EV power outside supported range")
        if not isinstance(self.required, bool):
            raise ValueError("Required priority must be a boolean")
        if (strategy == "finish_by") != self.required:
            raise ValueError("Finish-by strategy and required priority must agree")
        object.__setattr__(self, "deadline", utc(self.deadline))


@dataclass(frozen=True, slots=True)
class Allocation:
    alias: str
    start: datetime
    end: datetime
    kwh: float
    price_sek_kwh: float

    @property
    def kw(self) -> float:
        return self.kwh * 4


@dataclass(frozen=True, slots=True)
class EVPlan:
    allocations: tuple[Allocation, ...]
    unmet_kwh: Mapping[str, float]
    total_cost_sek: float
    price_basis: str
    missing_price_slots: int
    usable_price_slots: int

    @property
    def price_complete(self) -> bool:
        return self.usable_price_slots > 0 and self.missing_price_slots == 0

    @property
    def price_coverage(self) -> float:
        count = self.usable_price_slots + self.missing_price_slots
        return self.usable_price_slots / count if count else 0.0


@dataclass(slots=True)
class _Edge:
    target: int
    reverse: int
    capacity: float
    cost: tuple[float, float]


_ZERO_COST = (0.0, 0.0)


def _cost_add(left: tuple[float, float], right: tuple[float, float]):
    return left[0] + right[0], left[1] + right[1]


def _cost_sub(left: tuple[float, float], right: tuple[float, float]):
    return left[0] - right[0], left[1] - right[1]


def _cost_less(left: tuple[float, float], right: tuple[float, float]) -> bool:
    return left[0] < right[0] - _EPS or (
        abs(left[0] - right[0]) <= _EPS and left[1] < right[1] - _EPS
    )


def _cost_negative(value: tuple[float, float]) -> bool:
    return value[0] < -_EPS or (abs(value[0]) <= _EPS and value[1] < -_EPS)


class _Network:
    """Residual graph with shortest augmenting paths and reduced-cost potentials."""

    def __init__(self, nodes: int):
        self.adj: list[list[_Edge]] = [[] for _ in range(nodes)]

    def add(self, source: int, target: int, capacity: float,
            cost: tuple[float, float] = _ZERO_COST) -> _Edge:
        forward = _Edge(target, len(self.adj[target]), capacity, cost)
        reverse = _Edge(source, len(self.adj[source]), 0.0, (-cost[0], -cost[1]))
        self.adj[source].append(forward)
        self.adj[target].append(reverse)
        return forward

    def _potentials(self, source: int) -> list[tuple[float, float]]:
        # Initial costs may be negative; Bellman-Ford initializes exact
        # shortest-distance potentials. Later searches use Dijkstra.
        dist: list[tuple[float, float] | None] = [None] * len(self.adj)
        dist[source] = _ZERO_COST
        for _ in range(len(self.adj) - 1):
            changed = False
            for u, edges in enumerate(self.adj):
                if dist[u] is None:
                    continue
                for edge in edges:
                    candidate = _cost_add(dist[u], edge.cost)
                    if edge.capacity > _EPS and (
                        dist[edge.target] is None or _cost_less(candidate, dist[edge.target])
                    ):
                        dist[edge.target] = candidate
                        changed = True
            if not changed:
                break
        return [value if value is not None else _ZERO_COST for value in dist]

    def maximize(self, source: int, sink: int) -> None:
        potential = self._potentials(source)
        size = len(self.adj)
        while True:
            dist: list[tuple[float, float] | None] = [None] * size
            previous: list[tuple[int, int] | None] = [None] * size
            dist[source] = _ZERO_COST
            queue = [(_ZERO_COST, source)]
            while queue:
                current, u = heapq.heappop(queue)
                if dist[u] is None or _cost_less(dist[u], current):
                    continue
                for index, edge in enumerate(self.adj[u]):
                    if edge.capacity <= _EPS:
                        continue
                    reduced = _cost_add(edge.cost, _cost_sub(potential[u], potential[edge.target]))
                    if _cost_negative(reduced):
                        raise ArithmeticError("Invalid reduced cost")
                    # Ignore only tiny secondary-coordinate roundoff at a
                    # zero primary cost; a negative primary cost is invalid.
                    if abs(reduced[0]) <= _EPS and reduced[1] < 0:
                        reduced = (0.0, 0.0)
                    candidate = _cost_add(current, reduced)
                    if dist[edge.target] is None or _cost_less(candidate, dist[edge.target]):
                        dist[edge.target] = candidate
                        previous[edge.target] = (u, index)
                        heapq.heappush(queue, (candidate, edge.target))
            if previous[sink] is None:
                return
            # A shortest augmentation is feasible and preserves min-cost
            # optimality. Reachability cannot expand after this augmentation.
            for index, distance in enumerate(dist):
                if distance is not None:
                    potential[index] = _cost_add(potential[index], distance)
            path = []
            node = sink
            while node != source:
                record = previous[node]
                if record is None:
                    raise ArithmeticError("Broken augmenting path")
                u, index = record
                path.append((u, index))
                node = u
            amount = min(self.adj[u][index].capacity for u, index in path)
            for u, index in path:
                edge = self.adj[u][index]
                edge.capacity -= amount
                self.adj[edge.target][edge.reverse].capacity += amount


def plan_ev(horizon: PriceHorizon, jobs: tuple[EVJob, ...], site_kw: float) -> EVPlan:
    """Plan energy using only known prices in full, unelapsed 15-minute slots.

    Each job may be served until the end of the last full slot at or before
    its deadline. All future slots have the same assumed total AC power cap.
    Missing prices never become zero or scheduled slots. Use one comparable
    price basis across the horizon: marginal buy if present throughout known
    future prices; otherwise spot only (not the total electricity bill).
    """
    if not isinstance(horizon, PriceHorizon) or len(horizon.slots) > MAX_SLOTS:
        raise ValueError("Expected a price horizon of at most 72 hours")
    jobs = tuple(jobs)
    if len(jobs) > MAX_JOBS or any(not isinstance(job, EVJob) for job in jobs):
        raise ValueError("Expected at most 16 EV jobs")
    if len({job.alias for job in jobs}) != len(jobs):
        raise ValueError("Duplicate EV alias")
    site_kw = finite(site_kw)
    if not 0 <= site_kw <= MAX_POWER_KW:
        raise ValueError("Site power outside supported range")

    # Stable node order provides deterministic tie breaking even if callers
    # reorder job input. Earlier deadlines first within each priority.
    jobs = tuple(sorted(jobs, key=lambda job: (
        0 if job.required else 1 if job.strategy == "asap" else 2,
        job.deadline, job.alias,
    )))
    future = tuple(slot for slot in horizon.slots if slot.start >= horizon.as_of)
    known = tuple(slot for slot in future if slot.interval is not None)
    price_basis = ("marginal_buy" if known and all(slot.interval.buy_sek_kwh is not None
                                                   for slot in known) else "spot_only")
    prices = tuple(slot.interval.buy_sek_kwh if price_basis == "marginal_buy"
                   else slot.interval.spot_sek_kwh for slot in known)
    if any(abs(price) > MAX_ABS_PRICE for price in prices):
        raise ValueError("Price outside supported planning range")

    mandatory_source, asap_source, economic_source = 0, 1, 2
    job_start = 3
    slot_start = job_start + len(jobs)
    sink = slot_start + len(known)
    graph = _Network(sink + 1)
    allocation_edges: list[tuple[EVJob, int, _Edge]] = []
    job_limits: dict[str, float] = {}
    for index, job in enumerate(jobs):
        node = job_start + index
        open_ended_limit = 0.0
        for t, slot in enumerate(known):
            if slot.end <= job.deadline:
                time_weight = float(t) if job.strategy == "asap" else 0.0
                edge = graph.add(node, slot_start + t, job.max_kw / 4,
                                 (time_weight, prices[t]))
                allocation_edges.append((job, t, edge))
                open_ended_limit += min(job.max_kw, site_kw) / 4
        job_limits[job.alias] = (job.required_kwh if job.required_kwh is not None
                                 else min(open_ended_limit, MAX_ENERGY_KWH))
    for t in range(len(known)):
        graph.add(slot_start + t, sink, site_kw / 4)

    # Separate sources establish each strategy's maximum feasible energy in
    # strict order. Residual paths can reroute earlier allocations, but a
    # later source cannot reduce the net flow already sent from earlier ones.
    for index, job in enumerate(jobs):
        if job.required:
            graph.add(mandatory_source, job_start + index, job_limits[job.alias])
    graph.maximize(mandatory_source, sink)
    for index, job in enumerate(jobs):
        if not job.required and job.strategy == "asap":
            graph.add(asap_source, job_start + index, job_limits[job.alias])
    graph.maximize(asap_source, sink)
    for index, job in enumerate(jobs):
        if not job.required and job.strategy == "economic":
            graph.add(economic_source, job_start + index, job_limits[job.alias])
    graph.maximize(economic_source, sink)

    allocations = []
    delivered: dict[str, list[float]] = {job.alias: [] for job in jobs}
    for job, t, edge in allocation_edges:
        amount = graph.adj[edge.target][edge.reverse].capacity
        if amount > _EPS:
            slot = known[t]
            allocations.append(Allocation(job.alias, slot.start, slot.end, amount, prices[t]))
            delivered[job.alias].append(amount)
    allocations.sort(key=lambda allocation: (allocation.start, allocation.alias))
    unmet = {job.alias: max(0.0, job.required_kwh - fsum(delivered[job.alias]))
             for job in jobs if job.required_kwh is not None}
    unmet = {alias: 0.0 if value <= _EPS else value for alias, value in unmet.items()}
    return EVPlan(
        tuple(allocations), MappingProxyType(unmet),
        fsum(a.kwh * a.price_sek_kwh for a in allocations),
        price_basis, len(future) - len(known), len(known),
    )
