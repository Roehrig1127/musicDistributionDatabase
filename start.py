import argparse

from backend import queryManagement
from frontend.login import login


def main():
    parser = argparse.ArgumentParser(description="Run with the specified SQLite database.")
    parser.add_argument("database", help="Path to the SQLite database file")
    args = parser.parse_args()

    queryManagement.database = args.database

    login()



if __name__ == "__main__":
    main()
