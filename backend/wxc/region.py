"""Which country's rules a place uses, from its time zone.

A place carries only a name, a position and an IANA time zone, and a time zone belongs to one
country, so nothing new has to be stored. Same list in web/js/region.js and PlaceRegion.swift;
tests/fixtures/region/zones.json keeps the three equal.
"""
from __future__ import annotations

US_ZONES = frozenset("""
America/Adak America/Anchorage America/Atka America/Boise America/Chicago America/Denver America/Detroit
America/Fort_Wayne America/Indianapolis America/Juneau America/Knox_IN America/Los_Angeles America/Louisville
America/Menominee America/Metlakatla America/New_York America/Nome America/Phoenix America/Puerto_Rico
America/Shiprock America/Sitka America/St_Thomas America/Virgin America/Yakutat Navajo
Pacific/Guam Pacific/Honolulu Pacific/Johnston Pacific/Midway Pacific/Pago_Pago Pacific/Saipan
Pacific/Samoa Pacific/Wake
""".split())
US_PREFIXES = ("America/Indiana/", "America/Kentucky/", "America/North_Dakota/", "US/")


BC_ZONES = frozenset("""
America/Creston America/Dawson_Creek America/Fort_Nelson America/Vancouver Canada/Pacific
""".split())


def is_bc(timezone: str | None) -> bool:
    """True in British Columbia, apart from the south east corner on Alberta's time."""
    return timezone in BC_ZONES


def is_us(timezone: str | None) -> bool:
    """True in the United States and its territories, where the National Weather Service issues forecasts."""
    return bool(timezone) and (timezone in US_ZONES or timezone.startswith(US_PREFIXES))
