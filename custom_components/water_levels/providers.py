"""The countries named in this integration, one provider each, and who reads them.

A country is a `CountryProvider` and a coordinator class, which say how its stations appear.
The Water Levels service finds and reads the stations of nearly all of them. A new country goes
in the service and needs no line here (`service_catalogue.py`): only one the service may not
read has a client of its own in this integration.
"""

from __future__ import annotations

from .countries.canada import CanadaProvider
from .countries.colombia import ColombiaProvider
from .countries.czechia import CzechiaProvider
from .countries.denmark import DenmarkProvider
from .countries.england import EnglandProvider
from .countries.finland import FinlandProvider
from .countries.flanders import FlandersProvider
from .countries.france import FranceProvider
from .countries.germany import GermanyProvider
from .countries.ireland import IrelandProvider
from .countries.lithuania import LithuaniaProvider
from .countries.lombardy import LombardyProvider
from .countries.luxembourg import LuxembourgProvider
from .countries.netherlands import NetherlandsProvider
from .countries.norway import NorwayProvider
from .countries.poland import PolandProvider
from .countries.scotland import ScotlandProvider
from .countries.slovenia import SloveniaProvider
from .countries.sweden import SwedenProvider
from .countries.switzerland import SwitzerlandProvider
from .countries.united_states import UsaProvider
from .countries.wales import WalesProvider
from .countries.wallonia import WalloniaProvider
from .country import COUNTRY_PROVIDERS, CountryProvider
from .service_country import ServiceCountry, through_service

# The countries this integration reads itself. The publishers of Flanders and Wallonia let a user
# read the data, not clearly a service pass it on. Poland's now does, but the service leaves out
# the gauges that IMGW gives no position, and some of those report
READ_DIRECTLY: tuple[type[CountryProvider], ...] = (
    PolandProvider,
    FlandersProvider,
    WalloniaProvider,
)

# The countries the service reads whose stations had a source of their own here before it, and
# what the service offers of each
THROUGH_SERVICE: dict[type[CountryProvider], ServiceCountry] = {
    IrelandProvider: ServiceCountry("opw", has_levels=True, has_days=True, has_details=True),
    EnglandProvider: ServiceCountry("ea", has_levels=True, has_details=True, has_floods=True),
    ScotlandProvider: ServiceCountry("sepa", has_days=True),
    WalesProvider: ServiceCountry("nrw"),
    NorwayProvider: ServiceCountry("norway", has_levels=True, has_days=True),
    GermanyProvider: ServiceCountry(
        "pegelonline", has_levels=True, has_details=True, has_floods=True
    ),
    CanadaProvider: ServiceCountry(
        "environment_canada", has_days=True, has_details=True, has_floods=True
    ),
    FranceProvider: ServiceCountry("hubeau", has_days=True, has_details=True, has_floods=True),
    UsaProvider: ServiceCountry(
        "united_states", has_levels=True, has_days=True, has_details=True, has_floods=True
    ),
    CzechiaProvider: ServiceCountry("czechia", has_levels=True),
    LuxembourgProvider: ServiceCountry("luxembourg"),
    LithuaniaProvider: ServiceCountry("lithuania"),
    FinlandProvider: ServiceCountry("finland", has_details=True),
    NetherlandsProvider: ServiceCountry("netherlands", has_details=True),
    SwitzerlandProvider: ServiceCountry("foen"),
    DenmarkProvider: ServiceCountry("denmark", has_details=True),
    SloveniaProvider: ServiceCountry("slovenia", has_levels=True, has_details=True),
    LombardyProvider: ServiceCountry("lombardy", has_details=True),
    ColombiaProvider: ServiceCountry("colombia", has_details=True),
    # Its gauges have a flow and no level, so the service describes it to nobody else
    SwedenProvider: ServiceCountry("smhi", is_described=False),
}

NAMED_PROVIDERS: dict[str, type[CountryProvider]] = {
    provider.source: provider
    for provider in (
        *READ_DIRECTLY,
        *(through_service(shown, country) for shown, country in THROUGH_SERVICE.items()),
    )
}

# The service's codes of countries it has too, though they are read directly. Without them here
# each of their gauges would be found twice
READ_HERE_ALL_THE_SAME = {"poland": PolandProvider.source}

# The service's codes of the countries with a provider here. Any other is made from what the
# service says of it (`service_catalogue.py`), so a new country needs no line in this file.
CODES_KNOWN = {country.code for country in THROUGH_SERVICE.values()} | READ_HERE_ALL_THE_SAME.keys()

# The countries the service gives no outline of, so the setup picture keeps its own
WITHOUT_AN_OUTLINE: tuple[type[CountryProvider], ...] = (
    *READ_DIRECTLY,
    *(shown for shown, country in THROUGH_SERVICE.items() if not country.is_described),
)

COUNTRY_PROVIDERS.update(NAMED_PROVIDERS)
