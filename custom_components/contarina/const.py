"""Constants for the Contarina integration."""

DOMAIN = "contarina"

CONF_ZONE_ID = "zone_id"
CONF_REMINDER_START = "reminder_start"
CONF_REMINDER_END = "reminder_end"

DEFAULT_REMINDER_START = "12:00:00"
DEFAULT_REMINDER_END = "08:00:00"

# Codes used by the Contarina API -> key used by the integration and the cards.
WASTE_TYPES = {
    "1": "secco",
    "2": "vegetale",
    "3": "umido",
    "4": "vpl",
    "5": "carta",
}

WASTE_LABELS = {
    "secco": "Secco",
    "vegetale": "Vegetale",
    "umido": "Umido",
    "vpl": "VPL",
    "carta": "Carta",
}
