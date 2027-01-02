"""Locally editable source maps; original entry data stays backward compatible."""


def effective_sources(entry):
    return entry.options.get("sources", entry.data.get("sources", {}))


def updated_source_options(entry, sources, validate, *, allow_source_device_change=False):
    """Validate overrides and preserve unrelated options and provider identity."""
    device_id = validate(sources)
    if not allow_source_device_change and device_id != entry.data["source_device"]:
        raise ValueError("Source device cannot change")
    # Keep manual assignment and all unrelated options intact.
    return {**entry.options, "sources": dict(sources)}
