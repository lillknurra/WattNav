"""Assignment-bound local actions used by WattNav's packaged dashboard."""
from __future__ import annotations

from datetime import datetime

from ..const import DOMAIN
from .assignment_store import get_assignment_store

try:
    from homeassistant.exceptions import ServiceValidationError
except ImportError:  # Keep the repository's offline unit-test harness importable.
    class ServiceValidationError(ValueError):
        """Offline stand-in for Home Assistant's service validation error."""


SERVICE_APPLY_EV_CONTROL = "apply_ev_control"


class WattNavControlError(ServiceValidationError):
    """Stable, non-sensitive failure contract for the dashboard service."""

    def __init__(self, reason):
        super().__init__(f"WATTNAV_CONTROL:{reason}")
        self.reason = reason


async def async_apply_ev_control(call) -> None:
    """Apply one WattNav-owned control only if its assignment token is current.

    The entity is resolved from WattNav's own registered control entities; the
    caller cannot direct this service at an entity from another integration.
    The assignment check happens when Home Assistant dispatches the service,
    which also protects against a request queued before an assignment change.
    """
    data = call.data
    entity_id = data.get("entity_id")
    action = data.get("action")
    assignment_id = data.get("assignment_id")
    generation = data.get("assignment_generation")
    if (not isinstance(entity_id, str) or not isinstance(action, str)
            or not isinstance(assignment_id, str) or type(generation) is not int
            or generation < 0):
        raise WattNavControlError("invalid_input")

    control = next((entity for values in call.hass.data.get(f"{DOMAIN}.control_entities", {}).values()
                    for entity in values if getattr(entity, "entity_id", None) == entity_id), None)
    if control is None or getattr(control, "charger", None) is None:
        raise WattNavControlError("invalid_input")

    # A custom integration service does not inherit entity-service permission
    # checks. Preserve HA's per-entity control policy before dispatching.
    from homeassistant.auth.permissions.const import POLICY_CONTROL
    from homeassistant.exceptions import Unauthorized, UnknownUser

    user_id = getattr(getattr(call, "context", None), "user_id", None)
    if not user_id:
        raise WattNavControlError("permission_denied") from Unauthorized(
            context=call.context, entity_id=entity_id, permission=POLICY_CONTROL)
    user = await call.hass.auth.async_get_user(user_id)
    if user is None:
        raise WattNavControlError("permission_denied") from UnknownUser(
            context=call.context, entity_id=entity_id, permission=POLICY_CONTROL)
    if not user.permissions.check_entity(entity_id, POLICY_CONTROL):
        raise WattNavControlError("permission_denied") from Unauthorized(
            context=call.context, entity_id=entity_id, permission=POLICY_CONTROL)

    charger_id = control.charger.entry_id
    current = get_assignment_store(call.hass).assignment(charger_id)
    expected = {"id": assignment_id, "generation": generation}
    if current.vehicle_id != assignment_id or current.generation != generation:
        raise WattNavControlError("assignment_changed")

    async def dispatch(method, *args):
        try:
            await method(*args)
        except ValueError as err:
            reason = getattr(err, "reason", None)
            raise WattNavControlError(reason or "invalid_input") from err
        except (TypeError, KeyError, OverflowError) as err:
            raise WattNavControlError("invalid_input") from err
        except Exception as err:
            # Keep provider/local details out of the service response.
            raise WattNavControlError("service_failure") from err

    domain = entity_id.split(".", 1)[0]
    if action == "set_value" and domain == "number":
        method = getattr(control, "async_set_native_value", None)
        if method is None:
            raise WattNavControlError("service_failure")
        await dispatch(method, data.get("value"), expected)
    elif action == "select_option" and domain == "select":
        method = getattr(control, "async_select_option", None)
        if method is None:
            raise WattNavControlError("service_failure")
        await dispatch(method, data.get("option"), expected)
    elif action == "set_value" and domain == "datetime":
        raw_time = data.get("time")
        if isinstance(raw_time, str):
            method = getattr(control, "async_set_time", None)
            if method is None:
                raise WattNavControlError("service_failure")
            await dispatch(method, raw_time, expected)
            return
        method = getattr(control, "async_set_value", None)
        raw = data.get("datetime")
        if method is None or not isinstance(raw, str):
            raise WattNavControlError("invalid_input")
        try:
            value = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        except ValueError as err:
            raise WattNavControlError("invalid_deadline") from err
        await dispatch(method, value, expected)
    elif action == "press" and domain == "button":
        method = getattr(control, "async_press", None)
        if method is None:
            raise WattNavControlError("service_failure")
        await dispatch(method, expected)
    else:
        raise WattNavControlError("invalid_input")


def async_register_frontend_services(hass) -> None:
    """Register the dashboard's narrow, assignment-aware service endpoint."""
    if not hass.services.has_service(DOMAIN, SERVICE_APPLY_EV_CONTROL):
        hass.services.async_register(DOMAIN, SERVICE_APPLY_EV_CONTROL, async_apply_ev_control)
