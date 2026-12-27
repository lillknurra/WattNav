"""Bounded local simulation and redacted summaries."""
from dataclasses import dataclass
from datetime import datetime, timezone, timedelta
from .ev_inputs import prepare_scenario, next_quarter
from .ev_planner import plan_ev


@dataclass(frozen=True)
class AdvisorySnapshot:
    status: str
    checked_at: datetime
    result: object = None
    details: tuple = ()
    site_context: dict | None = None
    site_kw: float | None = None


def solve(prepared, now):
    """CPU-only; safe to execute in HA's executor."""
    horizon, jobs, site_kw, details, context = prepared
    try:
        result = plan_ev(horizon, jobs, site_kw)
    except (ValueError, ArithmeticError):
        return AdvisorySnapshot("invalid_inputs", now, details=details, site_context=context, site_kw=site_kw)
    if not details:
        status = "no_goals"
    elif not result.usable_price_slots:
        status = "waiting_for_prices"
    elif (any(d["required_kwh"] is None for d in details)
          or any(v > 1e-6 for v in result.unmet_kwh.values())
          or result.missing_price_slots):
        status = "partial"
    else:
        status = "simulated"
    return AdvisorySnapshot(status, now, result, details, context, site_kw)


def simulate(entries, goals, settings, price_state, now, invalidated=None):
    """Offline convenience wrapper used in regression tests."""
    try:
        prepared = prepare_scenario(entries, goals, settings, price_state, now, invalidated)
    except (ValueError, KeyError, TypeError, OverflowError):
        return AdvisorySnapshot("invalid_inputs", now)
    return solve(prepared, now)


def display_attributes(data):
    """Compact local slot matrix; no identifiers or raw upstream attributes."""
    result = data.result
    attrs = {"simulation_only": True, "goals": list(data.details),
             "assumed_ev_budget_kw": data.site_kw, "equalizer_observation": data.site_context}
    if result is None:
        return attrs
    aliases = [d["alias"] for d in data.details]
    start = next_quarter(data.checked_at)
    slots = {}
    for allocation in result.allocations:
        index = int((allocation.start - start) / timedelta(minutes=15))
        row = slots.setdefault(index, [round(allocation.price_sek_kwh, 5)] + [0] * len(aliases))
        row[1 + aliases.index(allocation.alias)] = round(allocation.kwh, 4)
    summary = []
    for detail in data.details:
        alias = detail["alias"]
        rows = [a for a in result.allocations if a.alias == alias]
        summary.append({"alias": alias, "charger": detail["charger"], "vehicle": detail.get("vehicle"),
                        "status": detail["status"], "planned_kwh": round(sum(a.kwh for a in rows), 3) if alias in result.unmet_kwh and result.usable_price_slots else None,
                        "unmet_kwh": (round(result.unmet_kwh[alias], 3) if alias in result.unmet_kwh else None),
                        "estimated_cost_sek": round(sum(a.kwh * a.price_sek_kwh for a in rows), 2) if alias in result.unmet_kwh and result.usable_price_slots else None,
                        "first_slot_utc": min((a.start for a in rows), default=None).isoformat() if rows else None,
                        "last_slot_end_utc": (max(a.start for a in rows)+timedelta(minutes=15)).isoformat() if rows else None})
    attrs.update(goal_summary=summary, price_basis=result.price_basis, missing_price_slots=result.missing_price_slots,
                 usable_price_slots=result.usable_price_slots, unmet_kwh={k: round(v, 3) for k, v in result.unmet_kwh.items()},
                 slot_start_utc=start.isoformat(), slot_minutes=15, slot_columns=["price_sek_kwh", *aliases],
                 schedule={str(k): v for k, v in sorted(slots.items())})
    return attrs


def redacted(data):
    return {"status": data.status if data else "unavailable",
            "goal_count": len(data.details) if data else 0,
            "goal_statuses": sorted(d["status"] for d in data.details) if data else [],
            "simulation_only": True}
