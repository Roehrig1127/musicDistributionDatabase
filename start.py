import argparse

from backend import queryManagement
from frontend.login import login

from listener import displayListenerInfo
from artist import displayArtistInfo


def main():
    """
    Program entry point, calls out to login.py to get user information, then passes
    to either listener.py or artist.py to begin the primary user loop.
    """

    parser = argparse.ArgumentParser(description="Run with the specified SQLite database.")
    parser.add_argument("database", help="Path to the SQLite database file")
    args = parser.parse_args()

    queryManagement.database = args.database

    userInfo = login()

    #At this point, userInfo holds info on whether the user is a listener or artist
    #and what their primary key is

    if userInfo[0] == "L":
        #Listener menu popup
        displayListenerInfo(userInfo[1][0])
        
    if userInfo[0] == "A":
        displayArtistInfo(userInfo[1][0])


if __name__ == "__main__":
    main()
