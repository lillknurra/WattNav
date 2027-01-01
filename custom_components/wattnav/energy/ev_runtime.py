"""Bounded local simulation and redacted summaries."""
from dataclasses import dataclass
from datetime import datetime, timedelta
from math import fsum
from .validation import PriceHorizon
from .ev_inputs import prepare_scenario, next_quarter, iso_time
from .ev_planner import plan_ev


@dataclass(frozen=True)
class AdvisorySnapshot:
    status: str
    checked_at: datetime
    result: object = None
    details: tuple = ()
    site_context: dict | None = None
    site_kw: float | None = None
    prices: PriceHorizon | None = None


def solve(prepared, now):
    """CPU-only; safe to execute in HA's executor."""
    horizon, jobs, site_kw, details, context = prepared
    try:
        result = plan_ev(horizon, jobs, site_kw)
    except (ValueError, ArithmeticError):
        return AdvisorySnapshot("invalid_inputs", now, details=details, site_context=context, site_kw=site_kw, prices=horizon)
    if not details:
        status = "no_goals"
    elif not result.usable_price_slots:
        status = "waiting_for_prices"
    elif (any(d["required_kwh"] is None and not d.get("open_ended_asap") for d in details)
          or any(v > 1e-6 for v in result.unmet_kwh.values())
          or result.missing_price_slots):
        status = "partial"
    else:
        status = "simulated"
    return AdvisorySnapshot(status, now, result, details, context, site_kw, horizon)


def simulate(entries, goals, settings, price_state, now, invalidated=None, assignments=None,
             paused=None, disconnect_observations=None, connection_interruptions=None):
    """Offline convenience wrapper used in regression tests."""
    try:
        prepared = prepare_scenario(entries, goals, settings, price_state, now, invalidated,
                                    assignments, paused, disconnect_observations,
                                    connection_interruptions)
    except (ValueError, KeyError, TypeError, OverflowError):
        return AdvisorySnapshot("invalid_inputs", now)
    return solve(prepared, now)


def price_summary(horizon):
    """Describe the exact accepted horizon, not the current HA sensor value."""
    if horizon is None:
        return None
    known = [slot for slot in horizon.slots if slot.interval is not None]
    spot = [slot.interval.spot_sek_kwh for slot in known]
    revisions = [slot.snapshot_observed_at for slot in known]
    return {
        "source": horizon.source,
        "area": horizon.area,
        "slot_start_utc": horizon.slots[0].start.isoformat(),
        "slot_minutes": 15,
        "total_slots": len(horizon.slots),
        "usable_price_slots": len(known),
        "missing_price_slots": len(horizon.slots) - len(known),
        "coverage_pct": round(100 * len(known) / len(horizon.slots), 1),
        "spot_min_sek_kwh": min(spot, default=None),
        "spot_max_sek_kwh": max(spot, default=None),
        "spot_mean_sek_kwh": fsum(spot) / len(spot) if spot else None,
        "negative_price_slots": sum(value < 0 for value in spot),
        # Revision time records when prices were obtained/observed, not published.
        "latest_price_observed_at_utc": max(revisions).isoformat() if revisions else None,
        "oldest_price_observed_at_utc": min(revisions).isoformat() if revisions else None,
    }


def display_attributes(data):
    """Compact local slot matrix; no identifiers or raw upstream attributes."""
    result = data.result
    goals = [{**detail, "connection_state": detail.get("connection_state", "unknown")}
             for detail in data.details]
    attrs = {"simulation_only": True, "goals": goals,
             "assumed_ev_budget_kw": data.site_kw, "equalizer_observation": data.site_context,
             "price_summary": price_summary(data.prices)}
    aliases = [d["alias"] for d in data.details]
    if result is not None:
        allocated = {(a.start, a.alias): a.kwh for a in result.allocations}
        timeline = []
        for slot in data.prices.slots if data.prices else ():
            interval = slot.interval
            price = None if interval is None else (
                interval.buy_sek_kwh if result.price_basis == "marginal_buy"
                else interval.spot_sek_kwh)
            timeline.append({
                "start_utc": slot.start.isoformat(),
                "price_sek_kwh": round(price, 5) if price is not None else None,
                "energy_kwh_by_ev": {
                    alias: round(allocated.get((slot.start, alias), 0.0), 4)
                    for alias in aliases
                },
            })
        attrs["timeline"] = timeline
    else:
        attrs["timeline"] = [{
            "start_utc": slot.start.isoformat(),
            "price_sek_kwh": None if slot.interval is None else round(
                slot.interval.buy_sek_kwh if slot.interval.buy_sek_kwh is not None
                else slot.interval.spot_sek_kwh, 5),
            "energy_kwh_by_ev": {},
        } for slot in data.prices.slots] if data.prices else []
    if result is None:
        return attrs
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
        has_plan_inputs = alias in result.unmet_kwh
        open_ended_asap = bool(detail.get("open_ended_asap"))
        required_kwh = detail.get("required_kwh")
        remaining_kwh = result.unmet_kwh.get(alias)
        already_satisfied = (required_kwh is not None and remaining_kwh is not None
                             and required_kwh <= 1e-6 and remaining_kwh <= 1e-6
                             and detail.get("status") in {
                                 "measured", "reported_soc", "manual_estimate"})
        eligible = (has_plan_inputs or open_ended_asap) and (result.usable_price_slots > 0 or already_satisfied)
        if open_ended_asap and eligible:
            outcome = "open_ended_asap"
        elif not has_plan_inputs or required_kwh is None or remaining_kwh is None:
            outcome = "unavailable"
        elif already_satisfied:
            outcome = "already_satisfied"
        elif remaining_kwh > 1e-6:
            outcome = "partial" if rows and fsum(a.kwh for a in rows) > 1e-9 else "no_allocation"
        else:
            outcome = "complete"
        summary.append({"alias": alias, "charger_id": detail["charger_id"],
                        "assignment_id": detail.get("assignment_id"),
                        "assignment_generation": detail.get("assignment_generation", 0),
                        "charger": detail["charger"], "vehicle": detail.get("vehicle"),
                        "status": detail["status"], "strategy": detail.get("strategy"),
                        "open_ended_asap": open_ended_asap,
                        "connection_state": detail.get("connection_state", "unknown"),
                        "target_pct": detail.get("target_pct"),
                        "confirmation_basis": detail.get("confirmation_basis"),
                        "soc_basis": detail.get("soc_basis"),
                        "soc_quality": detail.get("soc_quality"),
                        "soc_measured_at": detail.get("soc_measured_at"),
                        "soc_reported_at": detail.get("soc_reported_at"),
                        "soc_timestamp_source": detail.get("soc_timestamp_source"),
                        "plan_outcome": outcome,
                        "planned_kwh": round(fsum(a.kwh for a in rows), 3) if eligible else None,
                        "unmet_kwh": round(remaining_kwh, 3) if remaining_kwh is not None else None,
                        "estimated_cost_sek": round(fsum(a.kwh * a.price_sek_kwh for a in rows), 2) if eligible else None,
                        "first_slot_utc": min((a.start for a in rows), default=None).isoformat() if rows else None,
                        "last_slot_end_utc": (max(a.start for a in rows)+timedelta(minutes=15)).isoformat() if rows else None})
    attrs.update(goal_summary=summary, price_basis=result.price_basis, missing_price_slots=result.missing_price_slots,
                 usable_price_slots=result.usable_price_slots, unmet_kwh={k: round(v, 3) for k, v in result.unmet_kwh.items()},
                 slot_start_utc=start.isoformat(), slot_minutes=15, slot_columns=["price_sek_kwh", *aliases],
                 schedule={str(k): v for k, v in sorted(slots.items())})
    return attrs


def redacted(data):
    """Export bounded plan evidence; never copy provider data or local names.

    Relative slots use the public market horizon. Energy goals and allocations
    may still reveal charging habits, so the owner should review before sharing.
    """
    report = {"status": data.status if data else "unavailable",
              "goal_count": len(data.details) if data else 0,
              "goal_statuses": sorted(d["status"] for d in data.details) if data else [],
              "simulation_only": True, "price_summary": None, "plan": None}
    if not data:
        return report
    report["price_summary"] = price_summary(data.prices)
    if data.prices is not None:
        # Validated market prices only; null means missing, never a zero price.
        # Both series are aligned to the same quarter-indexed public horizon.
        report["spot_sek_kwh"] = [
            slot.interval.spot_sek_kwh if slot.interval else None
            for slot in data.prices.slots]
        report["buy_sek_kwh"] = [
            slot.interval.buy_sek_kwh if slot.interval else None
            for slot in data.prices.slots]
    result = data.result
    if result is None:
        return report

    start = next_quarter(data.checked_at)
    aliases = {detail["alias"]: f"EV {index}" for index, detail in enumerate(data.details, 1)}
    goals, schedule = [], {}
    for detail in data.details:
        alias = detail["alias"]
        rows = [a for a in result.allocations if a.alias == alias]
        open_ended_asap = bool(detail.get("open_ended_asap"))
        eligible = alias in result.unmet_kwh or open_ended_asap
        priced = eligible and bool(result.usable_price_slots)
        goal = {
            "alias": aliases[alias],
            "status": detail["status"],
            "strategy": detail.get("strategy", "finish_by" if detail.get("required") else "economic"),
            "open_ended_asap": open_ended_asap,
            "confirmation_basis": detail.get("confirmation_basis", "unknown"),
            "soc_basis": detail.get("soc_basis"),
            "soc_quality": detail.get("soc_quality"),
            "soc_measured_at": detail.get("soc_measured_at"),
            "soc_reported_at": detail.get("soc_reported_at"),
            "soc_timestamp_source": detail.get("soc_timestamp_source"),
            "energy_needed_kwh": detail["required_kwh"],
            "required": detail.get("required"),
            "max_kw": detail.get("max_kw"),
            "planned_kwh": fsum(a.kwh for a in rows) if priced else None,
            "unmet_kwh": result.unmet_kwh.get(alias) if eligible else None,
            "estimated_cost_sek": fsum(a.kwh * a.price_sek_kwh for a in rows) if priced else None,
        }
        # The number of eligible whole quarters suffices to check a deadline.
        # Omit exact departure and confirmation timestamps.
        if detail.get("departure"):
            goal["deadline_slot_exclusive"] = max(0, min(
                len(data.prices.slots) if data.prices else 0,
                (iso_time(detail["departure"]) - start) // timedelta(minutes=15)))
        goals.append(goal)
        for allocation in rows:
            index = str((allocation.start - start) // timedelta(minutes=15))
            schedule.setdefault(index, {})[aliases[alias]] = allocation.kwh
    report["plan"] = {
        "assumed_ev_budget_kw": data.site_kw,
        "price_basis": result.price_basis,
        "planned_kwh": fsum(a.kwh for a in result.allocations)
        if result.usable_price_slots and (result.unmet_kwh or any(d.get("open_ended_asap") for d in data.details)) else None,
        "estimated_cost_sek": result.total_cost_sek
        if result.usable_price_slots and (result.unmet_kwh or any(d.get("open_ended_asap") for d in data.details)) else None,
        "goals": goals,
        "schedule_kwh_by_slot": dict(sorted(schedule.items(), key=lambda item: int(item[0]))),
    }
    return report
