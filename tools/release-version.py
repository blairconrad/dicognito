import os
import re
import subprocess
import sys
from collections.abc import Sequence

RELEASE_NOTES_FILENAME = "src/dicognito/release_notes.md"
DEV_HEADING = re.compile(r"\A## (?P<version>\S+)\.dev\d+\n")
PRE_RELEASE = re.compile(r"\A(?P<base>\d+\.\d+\.\d+)(?P<phase>a|b|rc)(?P<number>\d+)\Z")
FINAL_RELEASE = re.compile(r"\A(?P<major>\d+)\.(?P<minor>\d+)\.(?P<micro>\d+)\Z")


def main(args: Sequence[str]) -> None:
    new_version_index = 0
    base_branch_index = 1
    max_args_count = 2

    if not (new_version_index < len(args) <= max_args_count):
        message = f"Usage: {sys.argv[0]} new-version [base-branch]"
        raise Exception(message)

    new_version = args[new_version_index]
    base_branch = args[base_branch_index] if len(args) == max_args_count else "main"
    next_dev_version = get_next_dev_version(new_version)

    print(f"Releasing {new_version} from {base_branch}")

    tools_dir = os.path.split(__file__)[0]
    os.chdir(os.path.split(tools_dir)[0])

    git("switch", base_branch)
    git("pull", "--ff-only", "origin", base_branch)

    release_notes = read_release_notes()
    dev_heading = DEV_HEADING.match(release_notes)
    if dev_heading:
        if versions_differ(dev_heading["version"], new_version):
            print(
                f"\nWARNING: the release notes say the next version is {dev_heading['version']}, "
                f"but {new_version} is being released."
            )
        release_notes = DEV_HEADING.sub(f"## {new_version}\n", release_notes, count=1)
    else:
        release_notes = f"## {new_version}\n\n{release_notes}"
    write_release_notes(release_notes)

    print(f"\nReleasing version {new_version} from {base_branch}. Changing {RELEASE_NOTES_FILENAME} like so:\n")
    git("diff", RELEASE_NOTES_FILENAME)
    print(f"\nAfter tagging, the release notes will start a {next_dev_version} section.")

    response = input("\n  Proceed (y/N)? ").lower() or "n"

    if response != "y":
        git("restore", RELEASE_NOTES_FILENAME)
        if response == "n":
            print("Release cancelled.")
        else:
            print(f"Unknown response '{response}'. Release cancelled.")
        return

    git("commit", "--quiet", "--message", f"Set version to {new_version}", RELEASE_NOTES_FILENAME)
    git("tag", new_version)

    write_release_notes(f"## {next_dev_version}\n\n{read_release_notes()}")
    git("commit", "--quiet", "--message", f"Set version to {next_dev_version}", RELEASE_NOTES_FILENAME)

    git("push", "origin", new_version, base_branch)


def get_next_dev_version(released_version: str) -> str:
    pre_release = PRE_RELEASE.match(released_version)
    if pre_release:
        next_number = int(pre_release["number"]) + 1
        return f"{pre_release['base']}{pre_release['phase']}{next_number}.dev0"

    final_release = FINAL_RELEASE.match(released_version)
    if final_release:
        next_micro = int(final_release["micro"]) + 1
        return f"{final_release['major']}.{final_release['minor']}.{next_micro}.dev0"

    message = f"Cannot release '{released_version}': expected X.Y.Z, or X.Y.Z followed by aN, bN or rcN."
    raise Exception(message)


def versions_differ(expected_version: str, released_version: str) -> bool:
    expected = split_version(expected_version)
    released = split_version(released_version)
    if expected is None or released is None:
        return True

    expected_base, expected_pre_release = expected
    released_base, released_pre_release = released
    if expected_base != released_base:
        return True
    return bool(expected_pre_release and released_pre_release and expected_pre_release != released_pre_release)


def split_version(version: str) -> tuple[str, str] | None:
    pre_release = PRE_RELEASE.match(version)
    if pre_release:
        return pre_release["base"], f"{pre_release['phase']}{pre_release['number']}"
    if FINAL_RELEASE.match(version):
        return version, ""
    return None


def read_release_notes() -> str:
    with open(RELEASE_NOTES_FILENAME, newline="\n") as release_notes_file:
        return release_notes_file.read()


def write_release_notes(release_notes: str) -> None:
    with open(RELEASE_NOTES_FILENAME, "w", newline="\n") as release_notes_file:
        release_notes_file.write(release_notes)


def git(*args: str) -> None:
    subprocess.run(("git", *args), check=True)


if __name__ == "__main__":
    main(sys.argv[1:])
