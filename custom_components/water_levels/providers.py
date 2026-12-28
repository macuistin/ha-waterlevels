"""The sources of Water Levels, one provider per country.

A country is a `CountryProvider` and a coordinator class. The coordinator reads its own
API, says how its station appears as a device, and may add its own sensors and options by
overriding the hooks on `StationCoordinator`. Everything else (the setup steps, platforms,
entities, thresholds, stale tracking) is shared. To add a country, write its provider and
coordinator and register the provider here.
"""

from __future__ import annotations

from .age_coordinator import LuxembourgProvider
from .arpal_coordinator import LombardyProvider
from .arso_coordinator import SloveniaProvider
from .chmi_coordinator import CzechiaProvider
from .const import (
    SOURCE_CH,
    SOURCE_CO,
    SOURCE_CZ,
    SOURCE_DK,
    SOURCE_EA,
    SOURCE_ECCC,
    SOURCE_FI,
    SOURCE_FR,
    SOURCE_LB,
    SOURCE_LT,
    SOURCE_LU,
    SOURCE_NL,
    SOURCE_NO,
    SOURCE_NRW,
    SOURCE_OPW,
    SOURCE_PEGELONLINE,
    SOURCE_SEPA,
    SOURCE_SI,
    SOURCE_US,
)
from .coordinator import StationCoordinator, WaterlevelCoordinator
from .country import COUNTRY_PROVIDERS, CountryProvider
from .ea_coordinator import EnvironmentAgencyCoordinator
from .eccc_coordinator import CanadaProvider
from .existenz_coordinator import SwitzerlandProvider
from .first_countries import EnglandProvider, IrelandProvider, ScotlandProvider
from .hubeau_coordinator import FranceProvider
from .ideam_coordinator import ColombiaProvider
from .imgw_coordinator import PolandProvider
from .lhmt_coordinator import LithuaniaProvider
from .nrw_coordinator import WalesProvider
from .nve_coordinator import NorwayProvider
from .pegelonline_coordinator import GermanyProvider
from .rws_coordinator import NetherlandsProvider
from .sepa_coordinator import SepaCoordinator
from .service_country import ServiceCountry, through_service
from .smhi_coordinator import SwedenProvider
from .spw_coordinator import WalloniaProvider
from .syke_coordinator import FinlandProvider
from .usgs_coordinator import UsaProvider
from .vandah_coordinator import DenmarkProvider
from .waterinfo_coordinator import FlandersProvider

# The coordinator of a station that is still its own entry, because it could not be moved
# under its country. An entry with no source is OPW (Ireland).
PROVIDERS: dict[str, type[StationCoordinator]] = {
    SOURCE_OPW: WaterlevelCoordinator,
    SOURCE_EA: EnvironmentAgencyCoordinator,
    SOURCE_SEPA: SepaCoordinator,
}

# Every country read by the integration itself, by its source
OWN_PROVIDERS: dict[str, type[CountryProvider]] = {
    provider.source: provider
    for provider in (
        IrelandProvider,
        EnglandProvider,
        ScotlandProvider,
        GermanyProvider,
        PolandProvider,
        CanadaProvider,
        FranceProvider,
        UsaProvider,
        CzechiaProvider,
        LuxembourgProvider,
        LithuaniaProvider,
        FinlandProvider,
        NetherlandsProvider,
        SwedenProvider,
        SwitzerlandProvider,
        DenmarkProvider,
        NorwayProvider,
        WalesProvider,
        FlandersProvider,
        WalloniaProvider,
        SloveniaProvider,
        LombardyProvider,
        ColombiaProvider,
    )
}

# The countries the service reads, by the source each has here, and what it offers of each.
# Poland, Flanders and Wallonia are not among them: their publishers' terms let a user read the
# data, not a service pass it on. Sweden publishes no levels.
SERVICE_COUNTRIES = {
    SOURCE_OPW: ServiceCountry("opw", has_levels=True, has_days=True),
    SOURCE_EA: ServiceCountry("ea", has_levels=True),
    SOURCE_SEPA: ServiceCountry("sepa", has_days=True),
    SOURCE_NRW: ServiceCountry("nrw"),
    SOURCE_NO: ServiceCountry("norway", has_levels=True, has_days=True),
    SOURCE_PEGELONLINE: ServiceCountry("pegelonline", has_levels=True),
    SOURCE_ECCC: ServiceCountry("environment_canada", has_days=True),
    SOURCE_FR: ServiceCountry("hubeau", has_days=True),
    SOURCE_US: ServiceCountry("united_states", has_levels=True, has_days=True),
    SOURCE_CZ: ServiceCountry("czechia", has_levels=True),
    SOURCE_LU: ServiceCountry("luxembourg"),
    SOURCE_LT: ServiceCountry("lithuania"),
    SOURCE_FI: ServiceCountry("finland"),
    SOURCE_NL: ServiceCountry("netherlands"),
    SOURCE_CH: ServiceCountry("foen"),
    SOURCE_DK: ServiceCountry("denmark"),
    SOURCE_SI: ServiceCountry("slovenia", has_levels=True),
    SOURCE_LB: ServiceCountry("lombardy"),
    SOURCE_CO: ServiceCountry("colombia"),
}

# The service's codes of the countries with a provider here. Any other is made from what the
# service says of it (`service_catalogue.py`), so a new country needs no line in this file.
CODES_KNOWN = OWN_PROVIDERS.keys() | {country.code for country in SERVICE_COUNTRIES.values()}

COUNTRY_PROVIDERS.update(OWN_PROVIDERS)
COUNTRY_PROVIDERS.update(
    {
        source: through_service(OWN_PROVIDERS[source], country)
        for source, country in SERVICE_COUNTRIES.items()
    }
)


def provider_for(source: str | None) -> type[StationCoordinator]:
    """The coordinator class for an entry's source.

    A country entry's source gives its stations' coordinator class, for the options.
    """
    if source in COUNTRY_PROVIDERS:
        return COUNTRY_PROVIDERS[source].coordinator_class
    return PROVIDERS.get(source or SOURCE_OPW, WaterlevelCoordinator)
