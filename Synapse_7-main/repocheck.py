import argparse
import sys
from pathlib import Path

# Keep scanned project folders untouched when running from source archives.
sys.dont_write_bytecode = True

from reports import to_csv, to_html, to_json, to_text
from scanner import scan_github_repository, scan_local_repository
from utils import GitHubApiError, ValidationError, validate_threshold_mib


def make_parser():
    parser = argparse.ArgumentParser(
        description="Inspect a local project folder or GitHub repository before opening or submitting it.",
        epilog="Examples: python repocheck.py samples/good  |  python repocheck.py --github https://github.com/AiNexus-Club/Synapse_7",
    )
    parser.add_argument(
        "folder",
        nargs="?",
        type=Path,
        help="path to a local folder or checked-out repository",
    )
    parser.add_argument(
        "--github",
        metavar="URL",
        help="public GitHub repository URL or owner/repo slug to inspect via the GitHub API",
    )
    parser.add_argument(
        "--threshold",
        type=float,
        default=1.0,
        help="large-file size cutoff in MiB (default: 1.0)",
    )
    parser.add_argument(
        "--format",
        choices=("text", "json", "csv", "html"),
        default="text",
        help="output format (default: text)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="optional file path to write the generated report",
    )
    parser.add_argument(
        "--token",
        help="optional GitHub personal access token (or set GITHUB_TOKEN env var)",
    )
    parser.add_argument(
        "--full",
        action="store_true",
        help="show complete path and finding lists in text output",
    )
    return parser


def main(argv=None):
    parser = make_parser()
    args = parser.parse_args(argv)

    if args.folder is not None and args.github is not None:
        parser.error("provide either a local folder or --github, not both")
    if args.folder is None and args.github is None:
        parser.error("provide a local folder path or --github URL")

    try:
        threshold = validate_threshold_mib(args.threshold)
        if args.github is not None:
            result = scan_github_repository(
                args.github,
                threshold_mib=threshold,
                token=args.token,
            )
        else:
            result = scan_local_repository(
                args.folder,
                threshold_mib=threshold,
            )
    except ValidationError as exc:
        parser.error(str(exc))
    except GitHubApiError as exc:
        print(f"GitHub scan failed: {exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"Could not scan target: {exc.strerror or type(exc).__name__}", file=sys.stderr)
        return 1

    if args.format == "json":
        rendered = to_json(result)
    elif args.format == "csv":
        rendered = to_csv(result)
    elif args.format == "html":
        rendered = to_html(result)
    else:
        rendered = to_text(result, full=args.full)

    if args.output is not None:
        try:
            args.output.write_text(rendered, encoding="utf-8")
        except OSError as exc:
            print(f"Could not write report to {args.output}: {exc}", file=sys.stderr)
            return 1
    else:
        try:
            print(rendered)
        except BrokenPipeError:
            return 1

    return 1 if result.metadata.read_problems else 0


if __name__ == "__main__":
    sys.exit(main())
