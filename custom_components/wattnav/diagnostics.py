"""Redacted diagnostics suitable for sharing; excludes credentials and VIN."""
async def async_get_config_entry_diagnostics(hass, entry):
    c = entry.runtime_data
    d = c.data
    if entry.data.get("provider") == "easee":
        from .const import DOMAIN
        from .providers.easee.model import assignment_state
        return {
            "version": "0.2.0", "provider": "easee",
            "last_update_success": c.last_update_success,
            "assignment": assignment_state(hass.config_entries.async_entries(DOMAIN), entry)[0],
            "configured_fields": sorted(entry.data["sources"]),
            "available_fields": sorted(k for k in d.readings if d.value(k) is not None) if d else [],
            "usable": d.usable() if d else False,
            "source_quality": d.quality() if d else "unavailable",
            "timestamp_source": "ha_observation",
        }
    return {
        "version": "0.2.0",
        "provider": entry.data.get("provider", "volkswagen"),
        "last_update_success": c.last_update_success,
        "request_status": d.status if d else None,
        "request_detected": d.request_detected if d else None,
        "checked_at": d.checked_at.isoformat() if d and d.checked_at else None,
        "fields": {k: {"quality": v.quality(), "timestamp_source": v.source}
                   for k, v in d.readings.items()} if d else {},
    }
