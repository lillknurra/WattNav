"""Redacted diagnostics suitable for sharing; excludes credentials and VIN."""
from .providers.sources import effective_sources


async def async_get_config_entry_diagnostics(hass, entry):
    c = entry.runtime_data
    d = c.data
    if entry.data.get("provider") == "ev_advisory":
        from .energy.ev_runtime import redacted
        return {"version": "0.3.12", "provider": "ev_advisory", "last_update_success": c.last_update_success, **redacted(d)}
    if entry.data.get("provider") in {"easee", "equalizer"}:
        from .const import DOMAIN
        from .energy.assignment_store import get_assignment_store
        from .providers.easee.model import assignment_state
        assignments = get_assignment_store(hass)
        await assignments.async_load()
        provider = entry.data["provider"]
        return {
            "version": "0.3.12", "provider": provider,
            "last_update_success": c.last_update_success,
            **({"assignment": assignment_state(
                hass.config_entries.async_entries(DOMAIN), entry,
                assignments.assignment(entry.entry_id).vehicle_id,
                assignments.snapshot())[0]}
               if provider == "easee" else {}),
            "configured_fields": sorted(effective_sources(entry)),
            "available_fields": sorted(k for k in d.readings if d.value(k) is not None) if d else [],
            "usable": d.quality() == "observed" if d else False,
            "source_quality": d.quality() if d else "unavailable",
            "timestamp_source": "ha_observation",
        }
    return {
        "version": "0.3.12",
        "provider": entry.data.get("provider", "volkswagen"),
        "last_update_success": c.last_update_success,
        "request_status": d.status if d else None,
        "request_detected": d.request_detected if d else None,
        "checked_at": d.checked_at.isoformat() if d and d.checked_at else None,
        "fields": {k: {"quality": v.quality(), "timestamp_source": v.source}
                   for k, v in d.readings.items()} if d else {},
    }
