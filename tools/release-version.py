import os
import re
import subprocess
import sys
from collections.abc import Sequence

DEV_HEADING = re.compile(r"## (?P<version>\d+\.\d+\.\d+)\.dev\d+\n")


def default_version(release_notes: str) -> str:
    match = DEV_HEADING.match(release_notes)
    if not match:
        message = "The release notes have no '## x.y.z.devN' heading to take the version from; give the new version."
        raise Exception(message)
    return match.group("version")


def with_release_heading(release_notes: str, new_version: str) -> str:
    match = DEV_HEADING.match(release_notes)
    if match:
        return f"## {new_version}\n{release_notes[match.end() :]}"
    return f"## {new_version}\n\n{release_notes}"


def main(args: Sequence[str]) -> None:
    new_version_index = 0
    base_branch_index = 1
    max_args_count = 2

    if len(args) > max_args_count:
        message = f"Usage: {sys.argv[0]} [new-version [base-branch]]"
        raise Exception(message)

    base_branch = args[base_branch_index] if len(args) == max_args_count else "main"

    tools_dir = os.path.split(__file__)[0]
    os.chdir(os.path.split(tools_dir)[0])

    release_notes_filename = "src/dicognito/release_notes.md"

    git("switch", base_branch)
    git("pull", "--ff-only", "origin", base_branch)

    with open(release_notes_filename, newline="\n") as release_notes_file:
        release_notes = release_notes_file.read()

    new_version = args[new_version_index] if args else default_version(release_notes)
    print(f"Releasing {new_version} from {base_branch}")

    branch_name = f"prepare-release/{new_version}"
    git("switch", "--create", branch_name)
    release_notes = with_release_heading(release_notes, new_version)

    with open(release_notes_filename, "w", newline="\n") as release_notes_file:
        release_notes_file.write(release_notes)

    print(f"\nReleasing version {new_version} from {base_branch}. Changing {release_notes_filename} like so:\n")
    git("diff", release_notes_filename)

    response = input("\n  Proceed (y/N)? ").lower() or "n"

    if response == "y":
        pass
    elif response == "n":
        print("Update cancelled. Clean up yourself.")
        return
    else:
        print(f"Unknown response '{response}'. Aborting.")
        return

    git("commit", "--quiet", "--message", f"Set version to {new_version}", release_notes_filename)

    git("switch", "--quiet", base_branch)
    git("merge", "--quiet", "--no-ff", branch_name)
    git("branch", "--delete", "--force", branch_name)

    git("tag", new_version)
    git("push", "origin", new_version, base_branch)


def git(*args: str) -> None:
    subprocess.run(("git", *args), check=True)


if __name__ == "__main__":
    main(sys.argv[1:])
