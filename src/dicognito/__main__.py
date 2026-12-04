"""Anonymize one or more DICOM files' headers (not pixel data)."""

from __future__ import annotations

import glob
import logging
import os.path
import sys
from typing import TYPE_CHECKING

import pydicom
from pydicom.datadict import keyword_for_tag

from dicognito._config import parse_arguments
from dicognito.anonymizer import Anonymizer
from dicognito.exceptions import TagError
from dicognito.filters import BurnedInAnnotationGuard, SaveInPlace, SaveToSOPInstanceUID, Summarize
from dicognito.pipeline import Pipeline
from dicognito.value_keeper import ValueKeeper

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

    from pydicom.tag import BaseTag

logger = logging.getLogger(__name__)


def _get_filenames_from_source(source: str) -> Iterable[str]:
    if os.path.isfile(source):
        yield source
    elif os.path.isdir(source):
        for dirpath, _, filenames in os.walk(source):
            for filename in filenames:
                yield os.path.join(dirpath, filename)
    else:
        for expanded_source in glob.glob(source):
            for filename in _get_filenames_from_source(expanded_source):
                yield filename


def _get_filenames_from_sources(sources: Iterable[str]) -> Iterable[str]:
    for source in sources:
        yield from _get_filenames_from_source(source)


def _get_datasets_from_sources(sources: Iterable[str]) -> Iterable[pydicom.dataset.Dataset]:
    for filename in list(_get_filenames_from_sources(sources)):
        dataset = _read_dataset(filename)
        if dataset is None:
            logger.info("File %s appears not to be DICOM. Skipping.", filename)
            continue
        with dataset:
            yield dataset


def _read_dataset(filename: str) -> pydicom.dataset.FileDataset | None:
    try:
        return pydicom.dcmread(filename, force=False)
    except pydicom.errors.InvalidDicomError:
        pass

    # Some files have no preamble and "DICM" prefix but are still DICOM and may hold patient data.
    # Any file can be read with force=True, so only treat it as DICOM if it holds a known data element.
    # Look at the tags only, as decoding the values of a non-DICOM file can raise.
    dataset = pydicom.dcmread(filename, force=True)
    if any(map(_is_known_data_element, dataset.keys())):
        return dataset
    return None


def _is_known_data_element(tag: BaseTag) -> bool:
    # Non-DICOM bytes parse to unknown tags, or to tags that never hold data: command elements (0000,xxxx),
    # such as (0000,0000) from a run of zero bytes, item delimiters (FFFE,xxxx) and group lengths (gggg,0000).
    return tag.group not in (0x0000, 0xFFFE) and tag.element != 0 and bool(keyword_for_tag(tag))


def main(main_args: Sequence[str] | None = None) -> None:
    """Run the anonymizer."""
    if main_args is None:
        main_args = sys.argv[1:]

    args = parse_arguments(main_args)

    numeric_level = getattr(logging, args.log_level.upper(), None)
    if not isinstance(numeric_level, int):
        msg = f"Invalid log level: {args.log_level}"
        raise ValueError(msg)  # noqa: TRY004
    logging.basicConfig(format="", level=numeric_level)

    if not args.in_place and not args.output_directory:
        logger.warning(
            "Neither --output-directory/-o nor --in-place/-i were specified. This will be an error in the future.",
        )

    anonymizer = Anonymizer(id_prefix=args.id_prefix, id_suffix=args.id_suffix, seed=args.seed)
    if args.keep_elements:
        try:
            for keep_element in args.keep_elements:
                anonymizer.add_element_handler(ValueKeeper(keep_element))
        except TagError as e:
            print(f"Error when attempting to keep element value: {e}", file=sys.stderr)
            sys.exit(1)

    pipeline = Pipeline()
    pipeline.add(BurnedInAnnotationGuard(args.assume_burned_in_annotation, args.on_burned_in_annotation))
    if not args.quiet:
        pipeline.add(Summarize())
    pipeline.add((args.output_directory and SaveToSOPInstanceUID(args.output_directory)) or SaveInPlace())

    pipeline.before_any()

    for dataset in _get_datasets_from_sources(args.sources):
        try:
            pipeline.before_each(dataset)
            anonymizer.anonymize(dataset)
            pipeline.after_each(dataset)
        except Exception:
            logger.exception("Error occurred while converting %s. Aborting.", dataset.filename)
            sys.exit(1)

    pipeline.after_all()


if __name__ == "__main__":
    main()
