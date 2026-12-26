"""Deterministic, read-only EV energy allocation for complete future quarters.

Lexicographic objectives: maximize mandatory energy served, then flexible
energy served, then minimize the cost of the resulting allocation. Mandatory
energy may be redistributed during flexible optimization, but its aggregate
cannot decrease. In an infeasible case the planner does not promise that any
particular mandatory car finishes; all individual deficits are explicit.

This is an advisory fluid-energy model, not an electrical controller.
The user-provided site budget is an assumed AC power limit, not a phase
current calculation, charger command or measurement of available power.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import heapq
from math import fsum, inf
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
    required_kwh: float
    deadline: datetime
    max_kw: float
    required: bool = True

    def __post_init__(self):
        nonempty(self.alias)
        if len(self.alias) > 200:
            raise ValueError("EV alias too long")
        for field in ("required_kwh", "max_kw"):
            object.__setattr__(self, field, finite(getattr(self, field)))
        if not 0 <= self.required_kwh <= MAX_ENERGY_KWH:
            raise ValueError("Energy requirement outside supported range")
        if not 0 < self.max_kw <= MAX_POWER_KW:
            raise ValueError("EV power outside supported range")
        if not isinstance(self.required, bool):
            raise ValueError("Required priority must be a boolean")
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
    cost: float


class _Network:
    """Residual graph with shortest augmenting paths and reduced-cost potentials."""

    def __init__(self, nodes: int):
        self.adj: list[list[_Edge]] = [[] for _ in range(nodes)]

    def add(self, source: int, target: int, capacity: float, cost: float = 0.0) -> _Edge:
        forward = _Edge(target, len(self.adj[target]), capacity, cost)
        reverse = _Edge(source, len(self.adj[source]), 0.0, -cost)
        self.adj[source].append(forward)
        self.adj[target].append(reverse)
        return forward

    def _potentials(self, source: int) -> list[float]:
        # Initial costs may be negative; Bellman-Ford initializes exact
        # shortest-distance potentials. Later searches use Dijkstra.
        dist = [inf] * len(self.adj)
        dist[source] = 0.0
        for _ in range(len(self.adj) - 1):
            changed = False
            for u, edges in enumerate(self.adj):
                if dist[u] == inf:
                    continue
                for edge in edges:
                    if edge.capacity > _EPS and dist[u] + edge.cost < dist[edge.target] - _EPS:
                        dist[edge.target] = dist[u] + edge.cost
                        changed = True
            if not changed:
                break
        return [v if v != inf else 0.0 for v in dist]

    def maximize(self, source: int, sink: int) -> None:
        potential = self._potentials(source)
        size = len(self.adj)
        while True:
            dist = [inf] * size
            previous: list[tuple[int, int] | None] = [None] * size
            dist[source] = 0.0
            queue = [(0.0, source)]
            while queue:
                current, u = heapq.heappop(queue)
                if current > dist[u] + _EPS:
                    continue
                for index, edge in enumerate(self.adj[u]):
                    if edge.capacity <= _EPS:
                        continue
                    reduced = edge.cost + potential[u] - potential[edge.target]
                    # Floating-point subtraction can yield tiny negatives.
                    if reduced < -1e-7:
                        raise ArithmeticError("Invalid reduced cost")
                    candidate = current + max(0.0, reduced)
                    if candidate < dist[edge.target] - _EPS:
                        dist[edge.target] = candidate
                        previous[edge.target] = (u, index)
                        heapq.heappush(queue, (candidate, edge.target))
            if previous[sink] is None:
                return
            # A shortest augmentation is feasible and preserves min-cost
            # optimality. Reachability cannot expand after this augmentation.
            for index, distance in enumerate(dist):
                if distance != inf:
                    potential[index] += distance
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
    jobs = tuple(sorted(jobs, key=lambda job: (not job.required, job.deadline, job.alias)))
    future = tuple(slot for slot in horizon.slots if slot.start >= horizon.as_of)
    known = tuple(slot for slot in future if slot.interval is not None)
    price_basis = ("marginal_buy" if known and all(slot.interval.buy_sek_kwh is not None
                                                   for slot in known) else "spot_only")
    prices = tuple(slot.interval.buy_sek_kwh if price_basis == "marginal_buy"
                   else slot.interval.spot_sek_kwh for slot in known)
    if any(abs(price) > MAX_ABS_PRICE for price in prices):
        raise ValueError("Price outside supported planning range")

    mandatory_source, flexible_source = 0, 1
    job_start = 2
    slot_start = job_start + len(jobs)
    sink = slot_start + len(known)
    graph = _Network(sink + 1)
    allocation_edges: list[tuple[EVJob, int, _Edge]] = []
    for index, job in enumerate(jobs):
        node = job_start + index
        if job.required:
            graph.add(mandatory_source, node, job.required_kwh)
        for t, slot in enumerate(known):
            if slot.end <= job.deadline:
                edge = graph.add(node, slot_start + t, job.max_kw / 4, prices[t])
                allocation_edges.append((job, t, edge))
    for t in range(len(known)):
        graph.add(slot_start + t, sink, site_kw / 4)

    # First solve mandatory-only flow to the maximum feasible amount at
    # minimum cost. Flexible source edges are added afterwards; no augmenting
    # path from that source can decrease net flow out of mandatory_source.
    graph.maximize(mandatory_source, sink)
    for index, job in enumerate(jobs):
        if not job.required:
            graph.add(flexible_source, job_start + index, job.required_kwh)
    graph.maximize(flexible_source, sink)

    allocations = []
    delivered: dict[str, list[float]] = {job.alias: [] for job in jobs}
    for job, t, edge in allocation_edges:
        amount = graph.adj[edge.target][edge.reverse].capacity
        if amount > _EPS:
            slot = known[t]
            allocations.append(Allocation(job.alias, slot.start, slot.end, amount, prices[t]))
            delivered[job.alias].append(amount)
    allocations.sort(key=lambda allocation: (allocation.start, allocation.alias))
    unmet = {job.alias: max(0.0, job.required_kwh - fsum(delivered[job.alias])) for job in jobs}
    unmet = {alias: 0.0 if value <= _EPS else value for alias, value in unmet.items()}
    return EVPlan(
        tuple(allocations), MappingProxyType(unmet),
        fsum(a.kwh * a.price_sek_kwh for a in allocations),
        price_basis, len(future) - len(known), len(known),
    )
