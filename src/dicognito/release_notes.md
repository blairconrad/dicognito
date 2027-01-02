## 1.0.0.dev0

### Output changes

- Remove private attributes, including private creator elements, by default, because they may hold identifying data ([#233](https://github.com/blairconrad/dicognito/pull/233)).  
  Add `--keep-private` (API: `Rule(Keep(), PRIVATE)`) to keep them all, unchanged.  
  Kept private attributes are no longer anonymized: private PN, DA, UI and MITRA Global Patient ID values in explicit-VR files stay as they are.
- Generate conformant UIDs using the UUID-derived "2.25." form ([#189](https://github.com/blairconrad/dicognito/issues/189)) (previously "2." plus a whole lot of digits)  
  The same seed now produces different UIDs than in earlier versions.
- Anonymize AdmissionID and ServiceEpisodeID ([#192](https://github.com/blairconrad/dicognito/issues/192))
- Anonymize ReferringPhysicianAddress and remove ReferringPhysicianTelephoneNumbers ([#192](https://github.com/blairconrad/dicognito/issues/192))
- Anonymize InstitutionAddress when there is no InstitutionName ([#192](https://github.com/blairconrad/dicognito/issues/192))
- Keep UIDs assigned by DICOM (those that start with "1.2.840.10008.") in every standard attribute, for example in CodingSchemeUID, MappingResourceUID and FrameOfReferenceUID ([#221](https://github.com/blairconrad/dicognito/issues/221))
- Keep vendor-defined UIDs in every attribute that holds SOP classes or transfer syntaxes, for example SOPClassesInStudy, AvailableTransferSyntaxUID and, in a DICOMDIR, ReferencedSOPClassUIDInFile and ReferencedTransferSyntaxUIDInFile ([#221](https://github.com/blairconrad/dicognito/issues/221))
- Replace ManufacturerDeviceClassUID ([#221](https://github.com/blairconrad/dicognito/issues/221))
- Anonymize InstitutionAddress ([#192](https://github.com/blairconrad/dicognito/issues/192))  
  It is replaced whether or not InstitutionName is present, and is no longer derived from InstitutionName, so keeping InstitutionName no longer keeps InstitutionAddress.
- Replace InstitutionName with a made-up name such as "EMERALD MOOR CLINIC" (previously a city and street, which could contradict the address) and no longer add an InstitutionAddress to a dataset that had none
- Leave empty values empty ([#194](https://github.com/blairconrad/dicognito/issues/194))  
  Empty identifiers such as PatientID, AccessionNumber, and StationName used to be replaced with one generated value, which made unrelated objects look related. Empty InstitutionName and InstitutionalDepartmentName values were also replaced.  
  An empty component of a multi-valued element also stays empty, and no longer causes an error in dates or person names.
- Derive replacement values with HMAC-SHA-256 instead of MD5 ([#249](https://github.com/blairconrad/dicognito/issues/249))  
  The same seed now produces different names, identifiers, addresses, institution names, and date offsets than in 0.19.x.
- Shift dates by a whole number of days, and keep times of day ([#256](https://github.com/blairconrad/dicognito/issues/256))  
  Every date moves to a different value than in 0.19.x, and a given date always moves to the same new date, whether or not it has a time.  
  TM values, and the time part of DT values, are no longer changed, so TM values with ":" are no longer rewritten without it.
- Set LongitudinalTemporalInformationModified to "MODIFIED" ([#256](https://github.com/blairconrad/dicognito/issues/256))

### Changed

- Use [Intended Effort Versioning (EffVer)](https://jacobtomlinson.dev/effver/), Macro.Meso.Micro, so a release's number shows the effort needed to upgrade. 1.0.0 is the first release numbered this way. See the [versioning and output stability policy](https://github.com/blairconrad/dicognito/blob/main/README.md#versioning-and-output-stability) and [ADR 2](https://github.com/blairconrad/dicognito/blob/main/docs/adr/0002-intended-effort-versioning.md). ([#212](https://github.com/blairconrad/dicognito/issues/212))
- Drop support for Python 3.10 ([#185](https://github.com/blairconrad/dicognito/issues/185))
- Define the [public Python API](https://github.com/blairconrad/dicognito/blob/main/README.md#python-api), and make everything else internal ([#247](https://github.com/blairconrad/dicognito/issues/247))  
  These modules now have a leading underscore in their names, with no aliases for the old names: `addressanonymizer`, `dataset_updater`, `datetimeanonymizer`, `equipmentanonymizer`, `filters`, `fixedvalueanonymizer`, `idanonymizer`, `pipeline`, `pnanonymizer`, `private_attributes`, `uianonymizer`, `unwantedelements`.  
  `Randomizer.seed` is no longer available, and constructing a `Randomizer` is not supported.
- Replace element handlers with rules ([#283](https://github.com/blairconrad/dicognito/issues/283))
  `Anonymizer.add_element_handler`, `dicognito.element_anonymizer`, and `dicognito.value_keeper` are removed, with no aliases.
  Give rules to `Anonymizer` instead. The first rule that matches an attribute applies, where the handler added last used to go first.

  Replace a `ValueKeeper`, such as this one:

  ```python
  from dicognito.anonymizer import Anonymizer
  from dicognito.value_keeper import ValueKeeper

  anonymizer = Anonymizer()
  anonymizer.add_element_handler(ValueKeeper("PatientName"))
  ```

  with a rule that keeps the attribute:

  ```python
  from dicognito.anonymizer import Anonymizer
  from dicognito.rules import Keep, Rule

  anonymizer = Anonymizer(rules=[Rule(Keep(), "PatientName")])
  ```

  Replace a custom handler, such as this one:

  ```python
  import zlib

  from dicognito.anonymizer import Anonymizer
  from dicognito.element_anonymizer import ElementAnonymizer


  class PatientIDReplacer(ElementAnonymizer):
      def __call__(self, dataset, data_element):
          if data_element.keyword != "PatientID":
              return False
          if data_element.value:
              data_element.value = f"TEST-{zlib.crc32(data_element.value.encode())}"
          return True

      def describe_actions(self):
          yield "Replace PatientID with a test ID"


  anonymizer = Anonymizer()
  anonymizer.add_element_handler(PatientIDReplacer())
  ```

  with a function and a rule:

  ```python
  from dicognito.anonymizer import Anonymizer
  from dicognito.rules import Replace, Rule


  def test_id(value, context):
      return f"TEST-{context.randomizer.to_int(value) % 10**6}"


  anonymizer = Anonymizer(rules=[Rule(Replace(test_id, "a test ID"), "PatientID")])
  ```

  The function is called once for each value that is not empty. Values derived from `context.randomizer` are consistent within one `Anonymizer`, as the built-in ones are.
  For a handler that does something else, write a custom action or selector: see the [README](https://github.com/blairconrad/dicognito/blob/main/README.md#changing-what-happens-to-an-attribute).
- Raise `ValueError` from `Randomizer.get_ints_from_ranges` when a supremum is less than 1, or when the product of the suprema is greater than 2**192 ([#249](https://github.com/blairconrad/dicognito/issues/249))

### New

- Override the default treatment of any attribute by passing rules from the new module `dicognito.rules` to `Anonymizer(rules=[...])` ([#283](https://github.com/blairconrad/dicognito/issues/283))
  For example, `Anonymizer(rules=[Rule(Remove(), "PatientAge")])` removes PatientAge, which is kept by default. See the [README](https://github.com/blairconrad/dicognito/blob/main/README.md#changing-what-happens-to-an-attribute).
- Support Python 3.15 ([#187](https://github.com/blairconrad/dicognito/issues/187))
- Warn (via logging) when anonymizing a file that dicognito has already anonymized, and anonymize it anyway ([#224](https://github.com/blairconrad/dicognito/issues/224))
- Keep a range of tags with one `--keep` (API: `Rule(Keep(), ...)`), where each `x` in a tag matches any hexadecimal digit ([#240](https://github.com/blairconrad/dicognito/issues/240))  
  For example, `--keep 60xx,3000` keeps Overlay Data in every overlay group.
- Accept lower-case hex digits and enclosing parentheses in a tag given to `--keep`, such as `(0020,000e)` ([#240](https://github.com/blairconrad/dicognito/issues/240))

### Fixed

- Fails to shift date/time values with a UTC offset suffix ([#211](https://github.com/blairconrad/dicognito/issues/211))
- Silently skips DICOM files that have no preamble, leaving them unanonymized ([#217](https://github.com/blairconrad/dicognito/issues/217))
- `--output-directory` silently overwrites an output file when two objects have the same SOP Instance UID; the second object now fails instead ([#225](https://github.com/blairconrad/dicognito/issues/225))
- `Anonymizer.describe_actions` says that OverlayData is kept when only one of the overlay groups is, such as `6000,3000`; such a tag is now described as `6000,3000` ([#240](https://github.com/blairconrad/dicognito/issues/240))
- Fails to anonymize an object with more than one value in InstitutionName, PatientAddress, RegionOfResidence, or CountryOfResidence ([#282](https://github.com/blairconrad/dicognito/issues/282))  
  Each value is now replaced. In IssuerOfPatientID and InstitutionalDepartmentName too, each value is replaced, where one value used to replace them all.
- An identifier, address, or other attribute that dicognito handles by name is replaced according to its value representation when a file gives it an unexpected one, such as PN for PatientID; it is now always handled by name ([#282](https://github.com/blairconrad/dicognito/issues/282))
- `--what-if` ignores the other options; it now describes what a run with the same options would do ([#259](https://github.com/blairconrad/dicognito/issues/259))  
  Mistakes in the other options, such as an unknown name given to `--keep`, are now errors with `--what-if` too.

### Additional Items

- Run the tests against the oldest pydicom that dicognito allows ([#227](https://github.com/blairconrad/dicognito/issues/227))

### With special thanks for contributions to this release from:

- [Chen-Yang Su](https://github.com/chenyangsu) &#x1F947;
- [JP](https://github.com/handcraftedbygod) &#x1F947;
- [KainanP](https://github.com/KainanP) &#x1F947;
- [Pradeep Peddineni](https://github.com/pradeeppeddineni) &#x1F947;
- [Vamsi](https://github.com/vamsibvv) &#x1F947;

## 0.19.1

### Fixed

- Console script fails with TypeError ([#196](https://github.com/blairconrad/dicognito/issues/196))

## 0.19.0

### Changed

- Relax DA and TM parsing to accept ACR-NEMA Standard 300-style values with "." in DAs and ":" in TMs.  
  Converted values will be written without these characters ([#182](https://github.com/blairconrad/dicognito/issues/182))

### New

- Support Python 3.13 ([#172](https://github.com/blairconrad/dicognito/issues/172))
- Support Python 3.14 ([#183](https://github.com/blairconrad/dicognito/issues/183))

### Fixed

- Fails to anonymize instances when Mitra Global Patient ID VR is OB ([#175](https://github.com/blairconrad/dicognito/issues/175))

## 0.18.0

### Changed

- Require pydicom 3.0.1 or higher ([#168](https://github.com/blairconrad/dicognito/issues/168))
- Drop support for Python 3.9 ([#168](https://github.com/blairconrad/dicognito/issues/168))
- Drop support for Python 3.8 ([#168](https://github.com/blairconrad/dicognito/issues/168))

### New

- Support Python 3.12 ([#168](https://github.com/blairconrad/dicognito/issues/168))

### Fixed

- Anonymization failure cites BytesIO object instead of input filename ([#159](https://github.com/blairconrad/dicognito/issues/159))

## 0.17.0

### New

- Retain selected elements' original values using `--keep <tag_name>`.
  The argument may be repeated to retain multiple elements' values.
  Elements are identified by name (e.g. "PatientName", "StudyDate") or by
  hexadecimal tag value (e.g. "0010,0010"). ([#155](https://github.com/blairconrad/dicognito/issues/155))
- `Anonymizer.add_element_handler` allows addition of new element handlers (even custom ones)
  to override existing behavior. ([#155](https://github.com/blairconrad/dicognito/issues/155))
- New element handler type `dicognito.value_keeper.ValueKeeper` that will
  keep element values as-is. ([#155](https://github.com/blairconrad/dicognito/issues/155))
- New `--what-if` flag shows intended anonymization actions (as appear in the project README)
  ([#163](https://github.com/blairconrad/dicognito/issues/163))

### Fixed

- `--output-directory` may create duplicate anonymized files ([#161](https://github.com/blairconrad/dicognito/issues/161))

### Additional Items

- Format code using [Ruff](https://ruff.rs/) ([#156](https://github.com/blairconrad/dicognito/issues/156))

## 0.16.0

### Changed

- Drop support for Python 3.7 ([#151](https://github.com/blairconrad/dicognito/issues/151))
- Require pydicom 2.3.1 or higher ([#136](https://github.com/blairconrad/dicognito/issues/136))

### New

- Officially support Python 3.11 ([#136](https://github.com/blairconrad/dicognito/issues/136))
- Complete list of element changes now listed in README ([#140](https://github.com/blairconrad/dicognito/issues/140))

### Fixed

- Version table format has bad separator ([#147](https://github.com/blairconrad/dicognito/issues/147))
- Private creator 0031,0020 breaks anonymization ([#157](https://github.com/blairconrad/dicognito/issues/157))

### Additional Items

- Lint code using [Ruff](https://ruff.rs/) ([#153](https://github.com/blairconrad/dicognito/issues/153))

## 0.15.0

### Changed

- If neither `--in-place`/`-i` or `--output-directory`/`-o` are specified on the command line, a
  warning will be printed ([#134](https://github.com/blairconrad/dicognito/issues/134))

  The anonymization will proceed as if `--in-place`/`-i` were specified.
  A future release will require that one of the options be specified.

### New

- `--in-place`/`-i` flag added to explicitly specify in place editing of source files ([#134](https://github.com/blairconrad/dicognito/issues/134))

  It's an error to specify both `--in-place`/`-i` and `--output-directory`/`-o`.

## 0.14.0

### Changed

- Now assuming DA fields are 8 characters long ([#123](https://github.com/blairconrad/dicognito/issues/123))
- Summary formatted as GitHub Flavored Markdown ([#125](https://github.com/blairconrad/dicognito/issues/125))
- Anonymized UI values are now consistent between runs if the same seed is supplied ([#126](https://github.com/blairconrad/dicognito/issues/126))

## 0.13.0

### New

- Command line options define how to detect and handle burned-in annotations in source
  ([#44](https://github.com/blairconrad/dicognito/issues/44),
   [#113](https://github.com/blairconrad/dicognito/issues/113)):
    ```bash
    dicognito --assume-burned-in-annotation if-yes --on-burned-in-annotation warn  # default
    dicognito --assume-burned-in-annotation unless-no
    dicognito --assume-burned-in-annotation never
    dicognito --on-burned-in-annotation fail
    ```
- Indicate filename when anonymization fails ([#120](https://github.com/blairconrad/dicognito/issues/120))
- Officially support Python 3.10 ([#115](https://github.com/blairconrad/dicognito/issues/115))

### Fixed

- Fails to anonymize LEI file with Mitra global patient ID when using pydicom 2.2.x ([#118](https://github.com/blairconrad/dicognito/issues/118))

### Additional Items

- Add type hints, per [PEP 484](https://www.python.org/dev/peps/pep-0484/)
  ([#111](https://github.com/blairconrad/dicognito/issues/111))
- Remove Python 2.7 shims ([#105](https://github.com/blairconrad/dicognito/issues/105))

### With special thanks for contributions to this release from:

- [justineclin](https://github.com/justineclin) &#x1F947;


## 0.12.0

### New

- Officially support Python 3.9 ([#99](https://github.com/blairconrad/dicognito/issues/99))
- Command line flag `--version` also outputs environmental info and pydicom version ([#103](https://github.com/blairconrad/dicognito/issues/103))

### Fixed

- Unable to anonymize dataset with encapsulated pixel data that contains embedded sequence delimiter ([#96](https://github.com/blairconrad/dicognito/issues/96))


## 0.11.0

### New

- Officially support Linux (tested on Ubuntu) ([#85](https://github.com/blairconrad/dicognito/issues/85))

### Changed

- Require pydicom 2.0.0 or higher ([#92](https://github.com/blairconrad/dicognito/issues/92))

### Fixed

- Deflated files are corrupt when anonymized from the command line ([#80](https://github.com/blairconrad/dicognito/issues/80))
- Date/time offset is not always the same for a given seed ([#86](https://github.com/blairconrad/dicognito/issues/86))
- Anonymizing dataset with StationName but no Modality fails ([#97](https://github.com/blairconrad/dicognito/issues/97))


## 0.10.0

### New

- Test on Python 3.8 as well as 3.7

### Fixed

- Same patient names anonymize differently when formatted differently ([#78](https://github.com/blairconrad/dicognito/issues/78))

## 0.9.1

### Fixed

- Fails to anonymize object with Issue Date of Imaging Service Request ([#72](https://github.com/blairconrad/dicognito/issues/72))

## 0.9.0

### New

- Add option to write anonymized files to another directory ([#69](https://github.com/blairconrad/dicognito/issues/69))

## 0.8.1

### Fixed

- Fails to anonymize TimeOfLastCalibration ([#66](https://github.com/blairconrad/dicognito/issues/66))

## 0.8.0

### Changed

- Drop support for Python 2.7 ([#63](https://github.com/blairconrad/dicognito/issues/63))
- Require pydicom 1.3 or higher ([#62](https://github.com/blairconrad/dicognito/issues/62))

### New

- Anonymize placer- and filler-order numbers ([#58](https://github.com/blairconrad/dicognito/issues/58))
- Anonymize Mitra Global Patient IDs ([#60](https://github.com/blairconrad/dicognito/issues/60))

### Fixed

- Fails on multi-valued dates and times ([#61](https://github.com/blairconrad/dicognito/issues/61))

## 0.7.1

### Fixed

- Command-line anonymizer fails if an object doesn't have an AccessionNumber ([#55](https://github.com/blairconrad/dicognito/issues/55))

## 0.7.0

### Changed

- Renamed "salt" to "seed" in command-line tool and `Anonymizer` class ([#49](https://github.com/blairconrad/dicognito/issues/49))

### New

- Provide `--version` flag and `__version__` attribute ([#47](https://github.com/blairconrad/dicognito/issues/47))
- Add De-identification Method after anonymizing ([#42](https://github.com/blairconrad/dicognito/issues/42))
- Add Patient Identity Removed element when appropriate ([#43](https://github.com/blairconrad/dicognito/issues/43))

### Additional Items

- Add API documentation ([#45](https://github.com/blairconrad/dicognito/issues/45))
- Enforce black formatting via tests ([#50](https://github.com/blairconrad/dicognito/issues/50))
- Enforce PEP-8 naming conventions via tests ([#53](https://github.com/blairconrad/dicognito/issues/53))

## 0.6.0

### Changed

- Made InstitutionName more unique ([#19](https://github.com/blairconrad/dicognito/issues/19))

### Additional Items

- Add how_to_build.md ([#8](https://github.com/blairconrad/dicognito/issues/8))
- Update CONTRIBUTING.md ([#9](https://github.com/blairconrad/dicognito/issues/9))
- Update package keywords and pointer to releases ([#37](https://github.com/blairconrad/dicognito/issues/37))
- Update docs in README ([#36](https://github.com/blairconrad/dicognito/issues/36))

## 0.5.0

### New

- Add option to anonymize directory trees ([#22](https://github.com/blairconrad/dicognito/issues/22))
- Support python 3.7 ([#31](https://github.com/blairconrad/dicognito/issues/31))

### Additional Items

- Format code using [black](https://black.readthedocs.io/en/stable/)
  ([#33](https://github.com/blairconrad/dicognito/issues/33))

## 0.4.0

### Changed

- Anonymize files in place ([#21](https://github.com/blairconrad/dicognito/issues/21))

### New

- Print summary of anonymized studies ([#2](https://github.com/blairconrad/dicognito/issues/2))

### Additional Items

- Use tox for testing ([#28](https://github.com/blairconrad/dicognito/issues/28))

## 0.3.1.post7

### Fixed

- Cannot anonymize instance lacking `PatientSex` ([#24](https://github.com/blairconrad/dicognito/issues/24))

### Additional Items

- Test on a CI environment ([#11](https://github.com/blairconrad/dicognito/issues/11))
- Add tools for preparing release branch and auto-deploying ([#17](https://github.com/blairconrad/dicognito/issues/17))

## 0.3.0

### New

- Add option to add a prefix or suffix for some IDs ([#1](https://github.com/blairconrad/dicognito/issues/1))


## 0.2.1

### New

- Initial release, with minimal functionality

### With special thanks for contributions to this release from:

- [Paul Duncan](https://github.com/paulsbduncan) &#x1F947;
