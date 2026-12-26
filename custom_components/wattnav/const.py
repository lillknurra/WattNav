"""WattNav integration constants."""
from datetime import timedelta

DOMAIN = "wattnav"
PLATFORMS = ["sensor", "binary_sensor", "button"]
UPDATE_INTERVAL = timedelta(minutes=15)
PORTAL = "https://eu-data-act.vwgroup-datahub.com/"
