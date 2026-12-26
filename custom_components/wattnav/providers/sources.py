"""Locally editable source maps; original entry data stays backward compatible."""


def effective_sources(entry):
    return entry.options.get("sources", entry.data.get("sources", {}))


def updated_source_options(entry, sources, validate):
    """Validate before storing an override; never change the upstream identity."""
    device_id = validate(sources)
    if device_id != entry.data["source_device"]:
        raise ValueError("Source device cannot change")
    # Keep manual assignment and all unrelated options intact.
    return {**entry.options, "sources": dict(sources)}
