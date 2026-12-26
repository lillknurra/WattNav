"""Redacted diagnostics suitable for sharing; excludes credentials and VIN."""
async def async_get_config_entry_diagnostics(hass, entry):
    c = entry.runtime_data
    d = c.data
    return {
        "version": "0.1.9",
        "provider": entry.data.get("provider", "volkswagen"),
        "last_update_success": c.last_update_success,
        "request_status": d.status if d else None,
        "request_detected": d.request_detected if d else None,
        "checked_at": d.checked_at.isoformat() if d and d.checked_at else None,
        "fields": {k: {"quality": v.quality(), "timestamp_source": v.source}
                   for k, v in d.readings.items()} if d else {},
    }
