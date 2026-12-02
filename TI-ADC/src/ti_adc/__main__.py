import argparse

from ti_adc import greet


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(prog="ti-adc", description="Print a greeting.")
    parser.add_argument("--name", default="world", help="who to greet (default: world)")
    args = parser.parse_args(argv)
    print(greet(args.name))


if __name__ == "__main__":
    main()
