"""Keep SDK multiprocessing callbacks in an importable module, never __main__."""

from .worker import main

if __name__ == "__main__":
    main()
