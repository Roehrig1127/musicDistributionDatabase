from datetime import date

from backend.queryManagement import executeQuery
from rich import print
from rich.panel import Panel
from rich.markup import escape
from typing import Callable

### Helpers

def _fmtLength(ms):
    """
    Input: an integer representing time in milliseconds
    Output: MM:SS where XX is minutes and SS is seconds
    """
    if ms is None:
        return "?:??"
    seconds = ms // 1000
    return f"{seconds // 60}:{seconds % 60:02d}"


def _fmtPrice(price):
    """
    Input: a positive float
    Output: "Free" is the input is 0, or the input formatted to a string otherwise
    """
    return "Free" if float(price) == 0 else f"${float(price):.2f}"


def _fmtDate(date):
    """
    Input: a SQL Timestamp object
    Output: the timestamp formatted to a string
    """
    return str(date)[:10] if date else "?"


def _menu(title: str, build: Callable[[], tuple[str, dict]], backKey='b', backLabel="Back"):
    # build function should return a message for the top of the menu and the actions that you can select from
    while True:
        msg, actions = build()
        if msg:
            msg += "\n\n"

        msg += "Choose an action:"
        for key, (label, _) in actions.items():
            msg += f"\n{key}. {label}"
        msg += f"\n{backKey}. {backLabel}"
        print(Panel(msg, title=escape(title)))

        key = input("> ").strip().lower()
        if key == backKey:
            return
        if key in actions:
            actions[key][1]()
        else:
            print("Invalid input, try again")

def user_choice(rows, fmt: Callable, title: str, emptyMsg="Nothing to show."):
    if not rows:
        print(Panel(emptyMsg, title=title))
        return None
    msg = ''
    for i, row in enumerate(rows, 1):
        msg += f"\n{i}. {fmt(row)}"
    print(Panel(msg, title=title)) # Prints out all of the options a user can submit

    # user selection
    while True:
        choice = input("Choose one (leave blank to return):")
        if not choice:
            return None
        if choice.isdigit() and 1 <= int(choice) <= len(rows):
            return rows[int(choice) - 1]
        print("Invalid input, try again")

def _fmtArtistRow(row):
    # row: (artist_ID, artist_name, artist_genre, ...)
    return f"{escape(row[1])} [dim]({escape(row[2] or 'no genre')})[/dim]"

def _fmtArtistRowFollowers(row):
    # row: (artist_id artist_name, artist_genre, Followers)
    return f"{escape(row[1])} [dim]({escape(row[2] or 'no genre')})[/dim] - {row[3]} followers"

def _fmtReleaseRow(row):
    # row: (release_title, release_date, artist_name, ...)
    return f"{escape(row[0])} [dim]by {escape(row[2])}, {_fmtDate(row[1])}[/dim]"

def _ownsRelease(username, title, date):
    """
    Returns the a release based on the user's username and uniquely identifiable 
    information on the release
    """
    return bool(executeQuery("""
        SELECT 1
        FROM ListenerCollection
        WHERE listener_username = ? AND release_title = ? AND release_date = ?
    """, (username, title, date)))


def _isFollowing(username, artistID):
    return bool(executeQuery("""
        SELECT 1
        FROM ListenerFollows
        WHERE listener_username = ? AND artist_ID = ?
    """, (username, artistID)))


### Listener menu

def displayListenerInfo(listener_username):
    """
    Primary user menu, entered from start.py
    Input: a user's username
    """
    username = listener_username

    def build():
        bio = executeQuery("""
            SELECT listener_bio
            FROM Listener
            WHERE listener_username = ?
        """, (username,))[0][0]
        msg = f"About me: {escape(bio or '(no bio)')}"

        #Defines all actions a user can take, with the leading number
        #defining the expected input strings and the lambda functions
        #being the executed functions if those strings are input
        actions: dict[str, tuple[str, Callable]] = {
            '1': ("View collection", lambda: viewCollection(username)),
            '2': ("Followed artists", lambda: followedArtists(username)),
            '3': ("View feed", lambda: viewFeed(username)),
            '4': ("Look up artists", lambda: lookUpArtists(username)),
            '5': ("Recommended artists", lambda: recommendedArtists(username)),
            '6': ("My stats & purchases", lambda: viewStats(username)),
            '7': ("Popular genres", lambda: popularGenres(username)),
            '8': ("Genres by artists", lambda: genresByArtistCount(username)),
            '9': ("View popular artists", lambda: popularArtists(username)),
            '10': ("Search by date", lambda: searchByDate(username)),
            '11': ("Top releases over time", lambda: topReleasesOverTime(username)),
            '12': ("Most posting artists", lambda: mostPostingArtists(username)),
            '13': ("Active artists this month", lambda: activeArtistsThisMonth(username)),
        }
        return msg, actions

    _menu(username, build, backKey='q', backLabel="Log out")
    print("Logged out. Goodbye!")


### User data stuff

def viewCollection(username):
    res = executeQuery("""
        SELECT DISTINCT lc.release_title, lc.release_date, a.artist_name
        FROM ListenerCollection AS lc
        JOIN MusicRelease AS r
            ON r.release_title = lc.release_title
            AND r.release_date = lc.release_date
        JOIN Artist AS a ON a.artist_ID = r.release_artist
        WHERE lc.listener_username = ?
        ORDER BY a.artist_name, lc.release_date
    """, (username,))
    row = user_choice(res, _fmtReleaseRow, "Collection", "Your collection is empty. Look up an artist to buy some music!")
    if row:
        viewRelease(username, row[0], row[1])


def followedArtists(username):
    res = executeQuery("""
        SELECT artist_ID, artist_name, artist_genre
        FROM ListenerFollows
        NATURAL JOIN Artist
        WHERE listener_username = ?
        ORDER BY artist_name
    """, (username,))
    row = user_choice(res, _fmtArtistRow, "Followed artists", "You aren't following anyone yet.")
    if row:
        viewArtist(username, row[0])


def viewFeed(username):
    # Statement 26 (most recent post per artist), limited to followed artists
    res = executeQuery("""
        SELECT Artist.artist_ID, artist_name, post_timestamp, post_body
        FROM (
            SELECT artist_id, MAX(post_timestamp) [latest]
            FROM Post
            WHERE artist_id IN (
                SELECT artist_ID FROM ListenerFollows WHERE listener_username = ?
            )
            GROUP BY artist_id
            HAVING latest IS NOT NULL
        ) S JOIN Artist ON Artist.artist_id = S.artist_id
        JOIN Post ON Post.artist_id = Artist.artist_id
        WHERE post_timestamp = latest
        ORDER BY post_timestamp DESC
    """, (username,))
    row = user_choice(
        res,
        lambda r: f"[bold]{escape(r[1])}[/bold] [dim]{r[2]}[/dim]\n   {escape(r[3] or '')}",
        "Feed: latest from artists you follow",
        "No posts yet. Follow some artists to fill your feed!", #message if there are no posts to view
    )
    if row:
        viewArtist(username, row[0])


### Artists

def lookUpArtists(username):
    term = input("Artist name or genre: ").strip()
    res = executeQuery("""
        SELECT artist_ID, artist_name, artist_genre
        FROM Artist
        WHERE artist_name LIKE ? OR artist_genre LIKE ?
        ORDER BY artist_name
    """,(f"%{term}%", f"%{term}%"))
    # Use the search term to check name and genre
    row = user_choice(res, _fmtArtistRow, f"Artists matching '{term}'","No artists found")
    if row:
        viewArtist(username, row[0])


def recommendedArtists(username):
    # Statement 28 (with follower overlap)
    res = executeQuery("""
        SELECT a.artist_ID, a.artist_name, a.artist_genre, COUNT(*) [Overlap]
        FROM ListenerFollows AS mine
        JOIN ListenerFollows AS others
            ON others.artist_ID = mine.artist_ID
            AND others.listener_username <> mine.listener_username
        JOIN ListenerFollows AS rec
            ON rec.listener_username = others.listener_username
        JOIN Artist AS a ON a.artist_ID = rec.artist_ID
        WHERE mine.listener_username = ?
          AND rec.artist_ID NOT IN (
              SELECT artist_ID FROM ListenerFollows WHERE listener_username = ?
          )
        GROUP BY a.artist_ID
        ORDER BY Overlap DESC, a.artist_name
        LIMIT 10
    """, (username, username))
    row = user_choice(res, _fmtArtistRow, "Recommended for you",
                  "No recommendations yet. Follow some artists first!")
    if row:
        viewArtist(username, row[0])


def viewArtist(username, artistID):
    def build():
        name, bio, genre = executeQuery("""
            SELECT artist_name, artist_bio, artist_genre
            FROM Artist
            WHERE artist_ID = ?
        """, (artistID,))[0]
        followers = executeQuery("""
            SELECT COUNT(*) FROM ListenerFollows WHERE artist_ID = ?
        """, (artistID,))[0][0]

        following = _isFollowing(username, artistID)

        msg = (f"[bold]{escape(name)}[/bold]\n"
               f"Genre: {escape(genre or 'N/A')}\n"
               f"Followers: {followers}" + ("  [green](following)[/green]" if following else "") +
               f"\n\n{escape(bio or '(no bio)')}")

        actions = {
            '1': ("Unfollow" if following else "Follow", lambda: toggleFollow(username, artistID, name)),
            '2': ("Discography", lambda: artistDiscography(username, artistID, name)),
            '3': ("Posts", lambda: artistPosts(artistID, name)),
            '4': ("Collaborators", lambda: artistCollaborators(username, artistID, name)),
            '5': ("Similar artists", lambda: similarArtists(username, artistID, name)),
        }
        return msg, actions

    _menu("Artist", build)


def toggleFollow(username, artistID, name):
    """
    Either removes a listener, artist pair from ListenerFollows
    or adds the pair, depending on if they are already in the table
    """
    if _isFollowing(username, artistID):
        executeQuery("""
            DELETE FROM ListenerFollows
            WHERE listener_username = ? AND artist_ID = ?
        """, (username, artistID))
        print(f"Unfollowed {escape(name)}.")
    else:
        executeQuery("""
            INSERT INTO ListenerFollows (listener_username, artist_ID)
            VALUES (?, ?)
        """, (username, artistID))
        print(f"[green]Now following {escape(name)}![/green]")


def artistDiscography(username, artistID, name):
    # Statement 9: Artist discography
    res = executeQuery("""
        SELECT release_title [Title], release_date [Date], release_type, release_price
        FROM MusicRelease
        WHERE release_artist = ?
        ORDER BY release_date DESC
    """, (artistID,))
    row = user_choice(
        res,
        lambda r: f"{escape(r[0])} [dim]({r[2]}, {_fmtDate(r[1])}, {_fmtPrice(r[3])})[/dim]",
        f"{name}: Discography",
        "This artist has no releases.",
    )
    if row:
        viewRelease(username, row[0], row[1])


def artistPosts(artistID, name):
    # Statement 1: Posts from an artist
    res = executeQuery("""
        SELECT post_timestamp as Timestamp, post_body as Body
        FROM Post
        WHERE artist_ID = ?
        ORDER BY post_timestamp DESC
    """, (artistID,))
    msg = "\n\n".join(f"[dim]{r[0]}[/dim]\n{escape(r[1] or '')}" for r in res)
    print(Panel(msg or "No posts yet.", title=escape(f"{name}: Posts")))


def artistCollaborators(username, artistID, name):
    # Statement 11: Artists credited on tracks released by this artist
    res = executeQuery("""
        SELECT DISTINCT a.artist_ID, a.artist_name, a.artist_genre
        FROM Artist AS a
        JOIN TrackCredits AS tc ON tc.artist_ID = a.artist_ID
        JOIN Track AS t ON t.track_ID = tc.track_ID
        JOIN MusicRelease AS r
            ON r.release_title = t.released_on_title
            AND r.release_date = t.released_on_date
        WHERE r.release_artist = ? AND a.artist_ID <> ?
    """, (artistID, artistID))
    row = user_choice(res, _fmtArtistRow, f"{name}: Collaborators", "No collaborators found.")
    if row:
        viewArtist(username, row[0])


def similarArtists(username, artistID, name):
    # Statement 28: Artists with the highest overlap in followers
    res = executeQuery("""
        SELECT B.artist_ID, artist_name, artist_genre, COUNT(A.listener_username) [Overlap]
        FROM ListenerFollows A
        JOIN ListenerFollows B ON A.listener_username = B.listener_username
            AND A.artist_ID <> B.artist_ID
        JOIN Artist ON Artist.artist_ID = B.artist_ID
        WHERE A.artist_ID = ?
        GROUP BY B.artist_ID
        ORDER BY Overlap DESC
        LIMIT 5
    """, (artistID,))
    row = user_choice(res,
                  lambda r: f"{_fmtArtistRow(r)} - {r[3]} shared followers",
                  f"Fans of {name} also follow",
                  "No similar artists found.")
    if row:
        viewArtist(username, row[0])

def popularArtists(listener_username):
    # Statement 17
    rows = executeQuery("""
        SELECT artist_ID, artist_name, artist_genre, COUNT(listener_username) [Followers]
        FROM Artist
        NATURAL JOIN ListenerFollows
        GROUP BY artist_name
        ORDER BY Followers DESC, artist_genre;
    """)
    row = user_choice(rows, _fmtArtistRowFollowers, "Most followed artists")
    if row:
        viewArtist(listener_username, row[0])

def popularGenres(listener_username):
    # Statement 19: Top five genres by total artist sales
    rows = executeQuery("""
        SELECT a.artist_genre, SUM(t.transaction_amount) AS total_amount
        FROM Artist AS a
        JOIN Transactions AS t ON t.artist_ID = a.artist_ID
        GROUP BY a.artist_genre
        ORDER BY total_amount DESC, a.artist_genre
        LIMIT 5
    """)
    row = user_choice(
        rows,
        lambda r: f"{escape(r[0] or 'No genre')} - ${r[1]:.2f} in sales",
        "Popular genres",
        "No genre sales found.",
    )
    if row:
        listGenreArtists(row[0], listener_username)


def genresByArtistCount(listener_username):
    # Statement 6: Number of artists per genre
    rows = executeQuery("""
        SELECT artist_genre [Genre], COUNT(*) [num_artists]
        FROM Artist
        GROUP BY Genre
        ORDER BY num_artists DESC;
    """)
    row = user_choice(
        rows,
        lambda r: f"{escape(r[0] or 'No genre')} - {r[1]} artists",
        "Genres by artist count",
    )
    if row:
        listGenreArtists(row[0], listener_username)

def listGenreArtists(genre, listener_username):
    rows = executeQuery("""
        SELECT artist_ID, artist_name, artist_genre
        FROM Artist
        WHERE artist_genre IS ?;
    """, (genre,))
    row = user_choice(rows, _fmtArtistRow, escape(f"{genre} artists") if genre else "Artists with no genre")
    if row:
        viewArtist(listener_username, row[0])


# Music

def searchByDate(username):

    #Validates that the user inputs a valid date into the input
    while True:
        term = input("Release date (YYYY-MM or YYYY-MM-DD, leave blank to return): ").strip()
        if not term:
            return
        fullDate = f"{term}-01" if len(term) == 7 else term
        try:
            if date.fromisoformat(fullDate).isoformat() == fullDate:
                break
        except ValueError:
            pass
        print("Enter a valid date in YYYY-MM or YYYY-MM-DD format.")

    # Statement 20: Artists who released music matching the given date
    # r.release_date LIKE ? is agnostic to if the date is specific or 
    # a month; it will return the corresponding data properly 
    rows = executeQuery("""
        SELECT DISTINCT a.artist_ID, a.artist_name, a.artist_genre
        FROM Artist AS a
        JOIN MusicRelease AS r ON r.release_artist = a.artist_ID
        WHERE r.release_date LIKE ? 
        ORDER BY a.artist_name, a.artist_ID
    """, (f"{term}%",))
    row = user_choice(
        rows,
        _fmtArtistRow,
        f"Artists with releases for {term}",
        "No releases found for that date.",
    )
    if row:
        viewArtist(username, row[0])

def mostPostingArtists(username):
    # Statement 22: Artists with the most posts
    rows = executeQuery("""
        WITH ArtistPostCounts AS (
            SELECT a.artist_ID, a.artist_name, a.artist_genre, COUNT(p.post_id) AS post_count
            FROM Artist AS a
            LEFT JOIN Post AS p ON p.artist_ID = a.artist_ID
            GROUP BY a.artist_ID
        )
        SELECT artist_ID, artist_name, artist_genre, post_count
        FROM ArtistPostCounts
        WHERE post_count = (SELECT MAX(post_count) FROM ArtistPostCounts)
        ORDER BY artist_name
    """)
    row = user_choice(
        rows,
        lambda r: f"{_fmtArtistRow(r)} - {r[3]} posts",
        "Most posting artists",
        "No artists found.",
    )
    if row:
        viewArtist(username, row[0])


def activeArtistsThisMonth(username):
    # Statement 25: Artists who posted or released music this month
    rows = executeQuery("""
        SELECT a.artist_ID, a.artist_name, a.artist_genre
        FROM Artist AS a
        WHERE EXISTS (
            SELECT 1
            FROM Post AS p
            WHERE p.artist_ID = a.artist_ID
              AND p.post_timestamp >= date('now', 'start of month')
              AND p.post_timestamp < date('now', 'start of month', '+1 month')
            UNION
            SELECT 1
            FROM MusicRelease AS m
            WHERE m.release_artist = a.artist_ID
              AND m.release_date >= date('now', 'start of month')
              AND m.release_date < date('now', 'start of month', '+1 month')
        )
        ORDER BY a.artist_name
    """)
    row = user_choice(rows, _fmtArtistRow, "Active artists this month","No active artists this month.")
    if row:
        viewArtist(username, row[0])


def topReleasesOverTime(username):
    # Statement 30: Highest-grossing release for each month of sales
    rows = executeQuery("""
        WITH ReleaseTotals AS (
            SELECT strftime('%Y-%m', t.transaction_timestamp) AS month,
                   r.release_title, r.release_date, a.artist_name,
                   SUM(t.transaction_amount) AS total
            FROM MusicRelease AS r
            JOIN Transactions AS t USING (release_title, release_date)
            JOIN Artist AS a ON a.artist_ID = r.release_artist
            GROUP BY month, r.release_title, r.release_date
        ), BestSelling AS (
            SELECT release_title, release_date, artist_name, month, MAX(total) AS earnings
            FROM ReleaseTotals
            WHERE month IS NOT NULL
            GROUP BY month
        )
        SELECT *
        FROM BestSelling
        ORDER BY month DESC
    """)
    row = user_choice(
        rows,
        lambda r: f"{r[3]} - {_fmtReleaseRow(r)} - ${r[4]:.2f} in sales",
        "Top releases over time",
        "No release sales found.",
    )
    if row:
        viewRelease(username, row[0], row[1])


def viewRelease(username, title, date):
    """
    Displays data about the input release identified by title and date
    """
    def build():
        info = executeQuery("""
            SELECT release_description, release_price, release_type,
                   artist_ID, artist_name
            FROM MusicRelease
            JOIN Artist ON artist_ID = release_artist
            WHERE release_title = ? AND release_date = ?
        """, (title, date))[0]
        desc, price, rtype, artistID, artistName = info
        tracks = _releaseTracks(title, date)
        owned = _ownsRelease(username, title, date)

        msg = (f"[bold]{escape(title)}[/bold] by {escape(artistName)}\n"
               f"{rtype} - released {_fmtDate(date)} - {_fmtPrice(price)}"
               + ("  [green](in your collection)[/green]" if owned else "")
               + f"\n\n{escape(desc or '')}\n\nTracks:")
        for i, t in enumerate(tracks, 1):
            msg += f"\n  {i}. {escape(t[1])} [dim]{_fmtLength(t[2])}[/dim]"
        if not tracks:
            msg += "\n  (no tracks)"

        actions = {}
        if owned:
            actions['1'] = ("Listen to a track",
                            lambda: listenToTrack(tracks, artistName))
            actions['2'] = ("Listen to the whole release",
                            lambda: listenToRelease(tracks, title, artistName))
        else:
            label = "Add to collection (free)" if float(price) == 0 else f"Buy ({_fmtPrice(price)})"
            actions['1'] = (label, lambda: buyRelease(username, title, date, price,
                                                      artistID, artistName))
        actions['3'] = ("View track credits", lambda: trackCredits(tracks))
        actions['4'] = ("Go to artist", lambda: viewArtist(username, artistID))
        return msg, actions

    _menu("Release", build)


def _releaseTracks(title, date):
    """
    Displays all tracks on a given release
    """
    return executeQuery("""
        SELECT track_ID, track_title, track_length
        FROM Track
        WHERE released_on_title = ? AND released_on_date = ?
        ORDER BY track_ID
    """, (title, date))


def buyRelease(username, title, date, price, artistID, artistName):
    """
    Allows a user to buy a release; the user is able to pay any price 
    so long as it is at least as much as the listed price, and is then added
    immediately to their collection via a trigger
    """
    price = float(price)

    while True:
        raw = input(f"Amount to pay (minimum {_fmtPrice(price)}, Enter for {_fmtPrice(price)}): $").strip()
        if not raw:
            amount = price
            break
        try:
            amount = round(float(raw), 2)
        except ValueError:
            print("[red]Please enter a number.[/red]")
            continue
        if amount < price:
            print(f"[red]Amount must be at least {_fmtPrice(price)}.[/red]")
            continue
        break

    message = input(f"Message to {artistName} (optional): ").strip() or None
    confirm = input(f"Confirm purchase of '{title}' for ${amount:.2f}? (y/n): ").strip().lower()
    if confirm != 'y':
        print("Purchase cancelled.")
        return

    executeQuery("""
        INSERT INTO Transactions (transaction_timestamp, transaction_amount,
            transaction_message, artist_ID, listener_username, release_title, release_date)
        VALUES (datetime('now'), ?, ?, ?, ?, ?, ?)
    """, (amount, message, artistID, username, title, date))

    # Statement 23 defines a trigger that does this automatically; the guard
    # keeps us from adding a duplicate row if that trigger is installed.
    executeQuery("""
        INSERT INTO ListenerCollection (listener_username, release_title, release_date)
        SELECT ?, ?, ?
        WHERE NOT EXISTS (
            SELECT 1 FROM ListenerCollection
            WHERE listener_username = ? AND release_title = ? AND release_date = ?
        )
    """, (username, title, date, username, title, date))

    print(f"[green]'{escape(title)}' was added to your collection![/green]")


def _listen(trackTitle, artistName, length):
    """
    Represents the act of listening to a track
    """
    print(f"[cyan] Listened to \"{escape(trackTitle)}\" by {escape(artistName)} "
          f"({_fmtLength(length)})[/cyan]")


def listenToTrack(tracks, artistName):
    """
    Allows the user to input a track to listen to
    """
    row = user_choice(tracks,
                  lambda t: f"{escape(t[1])} [dim]{_fmtLength(t[2])}[/dim]",
                  "Pick a track", "This release has no tracks.")
    if row:
        _listen(row[1], artistName, row[2])


def listenToRelease(tracks, title, artistName):
    if not tracks:
        print("This release has no tracks.")
        return
    for t in tracks:
        _listen(t[1], artistName, t[2])
    total = sum(t[2] or 0 for t in tracks)
    print(f"Finished listening to '{escape(title)}' ({_fmtLength(total)} total).")


def trackCredits(tracks):
    """
    Displays the credits for the given input track 
    """
    row = user_choice(tracks,
                  lambda t: f"{escape(t[1])} [dim]{_fmtLength(t[2])}[/dim]",
                  "Pick a track", "This release has no tracks.")
    if not row:
        return
    # Statement 16: Full credits of a track
    res = executeQuery("""
        SELECT artist_name [Artist], artist_role [Role]
        FROM Artist [a]
        JOIN TrackCredits [tc] ON tc.artist_id = a.artist_id
        WHERE track_ID = ?
    """, (row[0],))
    msg = "\n".join(f"{escape(r[0])} - {escape(r[1] or 'N/A')}" for r in res)
    print(Panel(msg or "No credits listed.", title=escape(f"Credits: {row[1]}")))


# Stats

def viewStats(username):
    collectionSize = executeQuery("""
        SELECT COUNT(*) FROM ListenerCollection WHERE listener_username = ?
    """, (username,))[0][0]
    followingCount = executeQuery("""
        SELECT COUNT(*) FROM ListenerFollows WHERE listener_username = ?
    """, (username,))[0][0]

    # Statement 18: Number of liked genres
    numGenres = executeQuery("""
        SELECT COUNT(DISTINCT artist_genre) [num_genres]
        FROM ListenerFollows
        NATURAL JOIN Artist
        WHERE listener_username = ?
    """, (username,))[0][0]

    purchases, spent = executeQuery("""
        SELECT COUNT(*), COALESCE(SUM(transaction_amount), 0)
        FROM Transactions
        WHERE listener_username = ?
    """, (username,))[0]

    # Statement 29: Favorite artists
    favorites = executeQuery("""
        WITH BoughtReleases AS (
            SELECT release_artist, COUNT(*) [releases]
            FROM ListenerCollection NATURAL JOIN MusicRelease
            WHERE listener_username = ?
            GROUP BY release_artist
        )
        SELECT artist_name, releases
        FROM BoughtReleases
        JOIN Artist ON artist_ID = release_artist
        WHERE releases = (SELECT MAX(releases) FROM BoughtReleases)
    """, (username,))

    recent = executeQuery("""
        SELECT transaction_timestamp, release_title, transaction_amount
        FROM Transactions
        WHERE listener_username = ?
        ORDER BY transaction_timestamp DESC
        LIMIT 5
    """, (username,))

    msg = (f"Releases in collection: {collectionSize}\n"
           f"Artists followed: {followingCount} across {numGenres} genres\n"
           f"Purchases: {purchases} (${float(spent):.2f} total)\n")
    if favorites:
        names = ", ".join(escape(f[0]) for f in favorites)
        msg += f"Favorite artist(s): {names} ({favorites[0][1]} releases)\n"
    msg += "\nRecent purchases:"
    for r in recent:
        msg += f"\n  [dim]{_fmtDate(r[0])}[/dim] {escape(r[1] or '(deleted release)')} - ${float(r[2]):.2f}"
    if not recent:
        msg += "\n  (none)"
    print(Panel(msg, title="My stats"))
