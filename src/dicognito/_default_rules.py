"""What dicognito does by default to each attribute, as an ordered list of rules."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dicognito._addressanonymizer import AddressAnonymizer
from dicognito._datetimeanonymizer import DateTimeAnonymizer
from dicognito._equipmentanonymizer import EquipmentAnonymizer
from dicognito._idanonymizer import IDAnonymizer
from dicognito._pnanonymizer import PNAnonymizer
from dicognito._rules import Context, Empty, Keep, Remove, Replace, Rule
from dicognito._selectors import PRIVATE, VR
from dicognito._uianonymizer import UIAnonymizer

if TYPE_CHECKING:
    from dicognito.randomizer import Randomizer

_MINIMUM_OFFSET_DAYS = 62
_MAXIMUM_OFFSET_DAYS = 730


class ReplaceActions:
    """The actions that replace values with ones made by the built-in replacers."""

    def __init__(self, randomizer: Randomizer, seed: str, id_prefix: str, id_suffix: str) -> None:
        """Create the actions. All values are derived from the randomizer, except for UIDs, which use the seed."""
        addresses = AddressAnonymizer(randomizer)
        equipment = EquipmentAnonymizer(randomizer, addresses)
        identifiers = IDAnonymizer(randomizer, id_prefix, id_suffix)
        names = PNAnonymizer(randomizer)
        uids = UIAnonymizer(seed)
        dates = DateTimeAnonymizer(
            -(randomizer.to_int("date_offset") % (_MAXIMUM_OFFSET_DAYS - _MINIMUM_OFFSET_DAYS) + _MINIMUM_OFFSET_DAYS)
        )

        def new_person_name(value: str, context: Context) -> str:
            return names.new_pn(context._dataset.get("PatientSex"), value)  # noqa: SLF001

        anonymized = "anonymized values"
        earlier = "anonymized values that precede the originals"
        self.country = Replace(lambda value, _context: addresses.get_country(value), anonymized)
        self.earlier_date = Replace(lambda value, _context: dates.shift_date(value), earlier)
        self.earlier_datetime = Replace(lambda value, _context: dates.shift_zoned_datetime(value), earlier)
        self.full_address = Replace(lambda value, _context: addresses.get_full_address(value), anonymized)
        self.identifier = Replace(lambda value, _context: identifiers.new_id(value), anonymized)
        self.institution = Replace(lambda value, _context: equipment.get_institution_name(value), anonymized)
        self.person_name = Replace(new_person_name, anonymized)
        self.region = Replace(lambda value, _context: addresses.get_region(value), anonymized)
        self.street_address = Replace(lambda value, _context: addresses.get_street_address(value), anonymized)
        self.uid = Replace(
            lambda value, _context: uids.replace_ui(value), "anonymized values, except values assigned by DICOM"
        )


def default_rules(replace: ReplaceActions) -> list[Rule]:
    """Return the default's rules. Named attributes come before value representations, which would hide them."""
    return [
        Rule(Remove(), PRIVATE),
        # The patient
        Rule(
            Remove(),
            "BranchOfService",
            "MedicalRecordLocator",
            "MilitaryRank",
            "Occupation",
            "PatientInsurancePlanCodeSequence",
            "PatientReligiousPreference",
            "PatientTelecomInformation",
            "PatientTelephoneNumbers",
            "ReferencedPatientPhotoSequence",
            "ResponsibleOrganization",
        ),
        Rule(replace.identifier, "OtherPatientIDs", "PatientID"),
        Rule(_fixed("DICOGNITO"), "IssuerOfPatientID"),
        Rule(replace.street_address, "PatientAddress"),
        Rule(replace.region, "RegionOfResidence"),
        Rule(replace.country, "CountryOfResidence"),
        # Visits, orders, and procedures
        Rule(
            replace.identifier,
            "AccessionNumber",
            "AdmissionID",
            "FillerOrderNumberImagingServiceRequest",
            "FillerOrderNumberImagingServiceRequestRetired",
            "FillerOrderNumberProcedure",
            "PerformedProcedureStepID",
            "PlacerOrderNumberImagingServiceRequest",
            "PlacerOrderNumberImagingServiceRequestRetired",
            "PlacerOrderNumberProcedure",
            "RequestedProcedureID",
            "ScheduledProcedureStepID",
            "ServiceEpisodeID",
            "StudyID",
        ),
        Rule(Empty(), "CurrentPatientLocation", "RequestingService"),
        # The referring physician
        Rule(Remove(), "ReferringPhysicianTelephoneNumbers"),
        Rule(replace.full_address, "ReferringPhysicianAddress"),
        # Institutions and equipment
        Rule(replace.institution, "InstitutionName"),
        Rule(replace.full_address, "InstitutionAddress"),
        Rule(_fixed("RADIOLOGY"), "InstitutionalDepartmentName"),
        Rule(replace.identifier, "StationName"),
        # UIDs that say nothing about the patient, even if vendor-defined, and without which the object can't be
        # interpreted. They are written as tags so that the behaviour doesn't depend on the installed pydicom's
        # dictionary. See docs/adr/0006-replace-uids-by-value.md.
        Rule(
            Keep(),
            "0000,0002",  # AffectedSOPClassUID
            "0000,0003",  # RequestedSOPClassUID
            "0002,0002",  # MediaStorageSOPClassUID
            "0002,0010",  # TransferSyntaxUID
            "0002,0012",  # ImplementationClassUID
            "0002,0032",  # RTVCommunicationSOPClassUID
            "0004,1510",  # ReferencedSOPClassUIDInFile
            "0004,1512",  # ReferencedTransferSyntaxUIDInFile
            "0004,151A",  # ReferencedRelatedGeneralSOPClassUIDInFile
            "0008,0016",  # SOPClassUID
            "0008,001A",  # RelatedGeneralSOPClassUID
            "0008,001B",  # OriginalSpecializedSOPClassUID
            "0008,0062",  # SOPClassesInStudy
            "0008,040E",  # StoredInstanceTransferSyntaxUID
            "0008,1150",  # ReferencedSOPClassUID
            "0008,115A",  # SOPClassesSupported
            "0008,3002",  # AvailableTransferSyntaxUID
            "0034,0003",  # FlowTransferSyntaxUID
            "0400,0010",  # MACCalculationTransferSyntaxUID
            "0400,0510",  # EncryptedContentTransferSyntaxUID
            "3010,0052",  # PertinentSOPClassesInStudy
            "3010,0053",  # PertinentSOPClassesInSeries
            heading="Keep SOP class, transfer syntax, and implementation class UIDs unchanged",
        ),
        # Everything else, by value representation
        Rule(replace.uid, VR("UI")),
        Rule(replace.person_name, VR("PN")),
        Rule(replace.earlier_date, VR("DA")),
        Rule(replace.earlier_datetime, VR("DT")),
    ]


def _fixed(value: str) -> Replace:
    return Replace(lambda _value, _context: value, f'"{value}"')
