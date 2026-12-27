"""Reference-count the single packaged dashboard strategy across config entries."""


def register_dashboard_resource(hass, entry_id, url, add_resource):
    entries = hass.data.setdefault("wattnav_frontend_entries", set())
    if not entries:
        add_resource(hass, url)
    entries.add(entry_id)


def unregister_dashboard_resource(hass, entry_id, url, remove_resource):
    entries = hass.data.setdefault("wattnav_frontend_entries", set())
    entries.discard(entry_id)
    if not entries:
        remove_resource(hass, url)
        return True
    return False
