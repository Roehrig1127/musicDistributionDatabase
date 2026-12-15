from backend.queryManagement import executeQuery

def _requiredInput(prompt):
    while True:
        value = input(prompt).strip()
        if value:
            return value
        print("This field is required.")


def login():
    """
    Logs the user in, returns of the following form:

    1. ("L", listener_username) if the user is a listener
    2. ("A", artist_username) is the user is an artist
    """

    print("Welcome to the Music Distribution Database!")
    handlers = {"L": listenerLogin, "A": artistLogin, "N": newUser}
    while True:
        choice = input("Are you a listener (L), artist (A), or a new user (N): ").strip().upper()
        if choice in handlers:
            return handlers[choice]()
        print("Please enter L, A, or N.")


def listenerLogin():
    """
    Queries the Listener database for the given listener input info
    returns ("L", listener_username)
    """
    while True:
        username = _requiredInput("Listener username: ")
        listeners = executeQuery(
            "SELECT listener_username, listener_email, listener_bio "
            "FROM Listener WHERE listener_username = ?;",
            (username,),
        )
        if listeners:
            print(f"Welcome, {listeners[0][0]}!")
            return ("L", listeners[0])
        print("No listener found with that username. Please try again.")


def artistLogin():
    """
    Queries the Listener database for the given artist input info
    returns ("A", artist_username)
    """
    while True:
        try:
            artistID = int(input("Artist ID: ").strip())
        except ValueError:
            print("Please enter a numeric integer ID.")
            continue
        artists = executeQuery(
            "SELECT artist_ID, artist_name, artist_email, artist_bio, artist_genre "
            "FROM Artist WHERE artist_ID = ?;",
            (artistID,),
        )
        if artists:
            print(f"Welcome, {artists[0][1]}!")
            print(artists[0])
            return ("A", artists[0])
        print("No artist found with that ID. Please try again.")


def newUser():
    """
    Creates a new user account, based on the input information

    Returns of the following form:
    1. ("L", listener_username) if the user is a listener
    2. ("A", artist_username) is the user is an artist
    """
    while True:
        userType = input("Create a listener (L) or artist (A) account: ").strip().upper()
        if userType in ("L", "A"):
            break
        print("Please enter L or A.")

    if userType == "L":
        while True:
            username = _requiredInput("Choose a listener username: ")
            if not executeQuery(
                "SELECT listener_username FROM Listener WHERE listener_username = ?;",
                (username,),
            ):
                break
            print("That username is already taken. Please choose another.")
        email = _requiredInput("Email: ")
        bio = input("Bio (optional): ").strip() or None
        # Statement 3: Insert a New Listener
        listener = executeQuery(
            "INSERT INTO Listener (listener_username, listener_email, listener_bio) "
            "VALUES (?, ?, ?) RETURNING listener_username, listener_email, listener_bio;",
            (username, email, bio),
        )[0]
        print(f"Listener account created. Your username is {listener[0]}.")
        return ("L", listener)

    name = _requiredInput("Artist name: ")
    email = _requiredInput("Email: ")
    bio = input("Bio (optional): ").strip() or None
    genre = input("Genre (optional): ").strip() or None
    artist = executeQuery(
        "INSERT INTO Artist (artist_name, artist_email, artist_bio, artist_genre) "
        "VALUES (?, ?, ?, ?) "
        "RETURNING artist_ID, artist_name, artist_email, artist_bio, artist_genre;",
        (name, email, bio, genre),
    )[0]
    print(f"Artist account created. Your artist ID is {artist[0]}.")
    return ("A", artist)
