"""Replace equipment-related values with something that obscures the patient's identity."""

from collections.abc import Iterator

import pydicom

from dicognito._addressanonymizer import AddressAnonymizer
from dicognito.element_anonymizer import ElementAnonymizer
from dicognito.randomizer import Randomizer


class EquipmentAnonymizer(ElementAnonymizer):
    """Equipment anonymizer."""

    def __init__(self, randomizer: Randomizer, address_anonymizer: AddressAnonymizer) -> None:
        """
        Create a new EquipmentAnonymizer.

        Parameters
        ----------
        randomizer : dicognito.randomizer.Randomizer
            Provides repeatable pseudo-random numbers for institution names.

        address_anonymizer : dicognito._addressanonymizer.AddressAnonymizer
            Provides anonymized address components.

        """
        self.randomizer = randomizer
        self.address_anonymizer = address_anonymizer

        self._element_anonymizers = {
            pydicom.datadict.keyword_dict["InstitutionName"]: self._anonymize_institution_name,
            pydicom.datadict.keyword_dict["InstitutionAddress"]: self._anonymize_institution_address,
            pydicom.datadict.keyword_dict["InstitutionalDepartmentName"]: self._anonymize_department_name,
        }

    def __call__(self, dataset: pydicom.dataset.Dataset, data_element: pydicom.DataElement) -> bool:
        """
        Replace equipment-related values with something that obscures the patient's identity.

        Parameters
        ----------
        dataset : pydicom.dataset.Dataset
            The dataset to operate on.

        data_element : pydicom.dataset.DataElement
            The current element. Will be anonymized if it has a value
            and if its keyword is one of InstitutionName,
            InstitutionAddress, or InstitutionalDepartmentName.
            Each is anonymized independently of the others.

        Returns
        -------
        True if the element is one of those handled, whether or not it had a value to replace,
        or False if not.

        """
        element_anonymizer = self._element_anonymizers.get(data_element.tag, None)
        if not element_anonymizer:
            return False

        if data_element.value:
            element_anonymizer(dataset, data_element)
        return True

    def describe_actions(self) -> Iterator[str]:
        """Describe the actions this anonymizer performs."""
        yield "Replace InstitutionName with anonymized values"
        yield "Replace InstitutionAddress with anonymized values"
        yield 'Replace InstitutionalDepartmentName with "RADIOLOGY"'

    def _anonymize_institution_name(
        self,
        dataset: pydicom.dataset.Dataset,  # noqa: ARG002
        data_element: pydicom.DataElement,
    ) -> None:
        data_element.value = self.get_institution_name(data_element.value)

    def _anonymize_institution_address(
        self,
        dataset: pydicom.dataset.Dataset,  # noqa: ARG002
        data_element: pydicom.DataElement,
    ) -> None:
        data_element.value = self.address_anonymizer.get_full_address(data_element.value)

    def _anonymize_department_name(
        self,
        dataset: pydicom.dataset.Dataset,  # noqa: ARG002
        data_element: pydicom.DataElement,
    ) -> None:
        data_element.value = "RADIOLOGY"

    def get_institution_name(self, original_value: str) -> str:
        """Generate a new institution name based on an original value."""
        (adjective_index, feature_index, type_index) = self.randomizer.get_ints_from_ranges(
            original_value,
            len(self._adjectives),
            len(self._features),
            len(self._types),
        )
        return f"{self._adjectives[adjective_index]} {self._features[feature_index]} {self._types[type_index]}"

    _adjectives = (
        # Colours
        "AMBER",
        "AZURE",
        "BLACK",
        "BLUE",
        "BRONZE",
        "COPPER",
        "CORAL",
        "CRIMSON",
        "EBONY",
        "EMERALD",
        "GOLDEN",
        "GREEN",
        "GREY",
        "INDIGO",
        "IVORY",
        "JADE",
        "RED",
        "RUBY",
        "RUSSET",
        "SAPPHIRE",
        "SCARLET",
        "SILVER",
        "VIOLET",
        "WHITE",
        # Weather and atmosphere
        "BLUSTERY",
        "BREEZY",
        "CLOUDY",
        "DRIZZLY",
        "FOGGY",
        "FROSTY",
        "HAZY",
        "ICY",
        "MISTY",
        "RAINY",
        "SNOWY",
        "STORMY",
        "SUNLIT",
        "SUNNY",
        "THUNDERING",
        "WINDY",
        # Directions and elevations
        "CENTRAL",
        "EAST",
        "EASTERN",
        "FAR",
        "HIGH",
        "INNER",
        "LOW",
        "LOWER",
        "MIDDLE",
        "MIDLAND",
        "NORTH",
        "NORTHEAST",
        "NORTHERN",
        "NORTHWEST",
        "OUTER",
        "SOUTH",
        "SOUTHEAST",
        "SOUTHERN",
        "SOUTHWEST",
        "UPPER",
        "WEST",
        "WESTERN",
        # Landscape qualities
        "BARREN",
        "BOUNTIFUL",
        "CLEAR",
        "DEEP",
        "DENSE",
        "DRY",
        "FERTILE",
        "FLAT",
        "FLOWING",
        "FORESTED",
        "GRASSY",
        "LUSH",
        "OPEN",
        "ROCKY",
        "ROLLING",
        "RUGGED",
        "SANDY",
        "SHADED",
        "SHADY",
        "STEEP",
        "STILL",
        "STONY",
        "VERDANT",
        "WILD",
        "WOODED",
        # Age, size, and character
        "ANCIENT",
        "BIG",
        "BRAVE",
        "FAIR",
        "FARAWAY",
        "FIRST",
        "FORGOTTEN",
        "GRAND",
        "GREAT",
        "HIDDEN",
        "LAST",
        "LITTLE",
        "LONESOME",
        "LOST",
        "MERRY",
        "NEW",
        "OLD",
        "PEACEFUL",
        "QUIET",
        "ROYAL",
        "SECRET",
        "SILENT",
        "SMALL",
        "TALL",
        "TINY",
        "WANDERING",
        # Light and celestial
        "BRIGHT",
        "DAWN",
        "DUSKY",
        "EVENING",
        "GLOWING",
        "MOONLIT",
        "MORNING",
        "SHINING",
        "STARLIT",
        "STARRY",
        "SUNRISE",
        "SUNSET",
        "TWILIGHT",
        # Regional and climatic
        "ALPINE",
        "ARCTIC",
        "BOREAL",
        "COASTAL",
        "EQUATORIAL",
        "HIGHLAND",
        "MARITIME",
        "MONSOON",
        "PACIFIC",
        "POLAR",
        "SUBALPINE",
        "SUBTROPICAL",
        "TROPICAL",
    )

    _features = (
        "ARROYO",
        "ATOLL",
        "BASIN",
        "BAY",
        "BEACH",
        "BEND",
        "BLUFF",
        "BOG",
        "BROOK",
        "BUTTE",
        "CANYON",
        "CAPE",
        "CEDAR",
        "CLIFF",
        "COAST",
        "COPSE",
        "COVE",
        "CRAG",
        "CREEK",
        "CREST",
        "DALE",
        "DELTA",
        "DELL",
        "DOWNS",
        "DUNE",
        "ESKER",
        "ESTUARY",
        "FALLS",
        "FELL",
        "FEN",
        "FIELD",
        "FIRTH",
        "FLATS",
        "FOOTHILLS",
        "FORD",
        "FOREST",
        "FJORD",
        "GLACIER",
        "GLADE",
        "GLEN",
        "GORGE",
        "GROVE",
        "GULCH",
        "GULLY",
        "HARBOUR",
        "HEATH",
        "HEIGHTS",
        "HIGHLANDS",
        "HILL",
        "HILLS",
        "HOLLOW",
        "INLET",
        "ISLAND",
        "ISLE",
        "KNOLL",
        "LAGOON",
        "LAKE",
        "LEDGE",
        "LOCH",
        "MARSH",
        "MEADOW",
        "MESA",
        "MOOR",
        "MOUNT",
        "MOUNTAIN",
        "OAK",
        "OASIS",
        "ORCHARD",
        "PALM",
        "PASS",
        "PEAK",
        "PINE",
        "PLAIN",
        "PLAINS",
        "PLATEAU",
        "POINT",
        "POND",
        "PRAIRIE",
        "QUARRY",
        "RANGE",
        "RAPIDS",
        "RAVINE",
        "REEF",
        "RIDGE",
        "RILL",
        "RIVER",
        "SAVANNA",
        "SHOAL",
        "SHORE",
        "SHORES",
        "SLOUGH",
        "SOUND",
        "SPRING",
        "SPRINGS",
        "STEPPE",
        "SUMMIT",
        "TARN",
        "THICKET",
        "TOR",
        "TUNDRA",
        "UPLAND",
        "VALE",
        "VALLEY",
        "VLEI",
        "WADI",
        "WOODLAND",
    )

    _types = (
        "CARE CENTRE",
        "CARE GROUP",
        "CARE NETWORK",
        "CLINIC",
        "COMMUNITY HOSPITAL",
        "DIAGNOSTIC CENTRE",
        "DIAGNOSTIC IMAGING",
        "GENERAL HOSPITAL",
        "HEALTH AUTHORITY",
        "HEALTH CENTRE",
        "HEALTH GROUP",
        "HEALTH NETWORK",
        "HEALTH REGION",
        "HEALTH SCIENCES CENTRE",
        "HEALTH SERVICES",
        "HEALTH SYSTEM",
        "HEALTH UNIT",
        "HEALTHCARE GROUP",
        "HEALTHCARE NETWORK",
        "HEALTHCARE SERVICES",
        "HOSPITAL",
        "IMAGING ASSOCIATES",
        "IMAGING CENTRE",
        "IMAGING GROUP",
        "IMAGING SERVICES",
        "MEDICAL ASSOCIATES",
        "MEDICAL CENTRE",
        "MEDICAL GROUP",
        "MEDICAL IMAGING",
        "MEDICAL SERVICES",
        "MEMORIAL HOSPITAL",
        "RADIOLOGY ASSOCIATES",
        "RADIOLOGY GROUP",
        "RADIOLOGY SERVICES",
        "REGIONAL HOSPITAL",
        "UNIVERSITY HOSPITAL",
    )
