"""Command-line entry point for TransferOps Intelligence."""

from importlib.metadata import version

DISTRIBUTION_NAME = "transferops-intelligence"
APPLICATION_NAME = "TransferOps Intelligence"


def get_version() -> str:
    """Return the installed distribution version."""
    return version(DISTRIBUTION_NAME)


def main() -> None:
    """Display the application identity and development status."""
    print(f"{APPLICATION_NAME} v{get_version()}")
    print("Project foundation - development in progress.")


if __name__ == "__main__":
    main()
