from decimal import Decimal, InvalidOperation

from backend.queryManagement import executeQuery
from listener import _menu, _fmtDate, _fmtLength, artistPosts, trackCredits, user_choice
from rich import print
from rich.markup import escape
from rich.panel import Panel

def _fmtMoney(value):
    return f"${value:.2f}"


def _show(title, lines, empty="Nothing to show."):
    print(Panel("\n".join(lines) or empty, title=escape(title)))


def displayArtistInfo(artistID):
    # Statement 21: View for artists who collab with one another
    executeQuery("""
        CREATE VIEW IF NOT EXISTS CollaboratingArtists AS
        SELECT DISTINCT r.release_artist AS primary_artist_ID, t.track_ID,
                        tc.artist_ID AS credited_artist_ID
        FROM MusicRelease AS r
        JOIN Track AS t ON t.released_on_title = r.release_title
                      AND t.released_on_date = r.release_date
        JOIN TrackCredits AS tc ON tc.track_ID = t.track_ID
        WHERE tc.artist_ID <> r.release_artist
    """)

    def build():
        name, bio, genre = executeQuery("""
            SELECT artist_name, artist_bio, artist_genre FROM Artist WHERE artist_ID = ?
        """, (artistID,))[0]

        # Statement 8: total earnings, including an artist with no sales.
        earnings = executeQuery("""
            SELECT COALESCE(SUM(transaction_amount), 0)
            FROM Transactions WHERE artist_ID = ?
        """, (artistID,))[0][0]

        followers = executeQuery("""
            SELECT COUNT(DISTINCT listener_username) FROM ListenerFollows WHERE artist_ID = ?
        """, (artistID,))[0][0]

        msg = (f"[bold]{escape(name)}[/bold] (artist ID: {artistID})\n"
               f"Genre: {escape(genre or 'N/A')}\nFollowers: {followers}\n"
               f"Total earnings: {_fmtMoney(earnings)}\n\n{escape(bio or '(no bio)')}")

        return msg, {
            '1': ("Recent transactions", lambda: recentTransactions(artistID)),
            '2': ("My releases & tracks", lambda: artistReleases(artistID)),
            '3': ("Edit bio", lambda: editBio(artistID)),
            '4': ("Adjust all release prices", lambda: adjustPrices(artistID)),
            '5': ("Collaborations", lambda: collaborations(artistID)),
            '6': ("Repeat collaborators", lambda: repeatCollaborators(artistID)),
            '7': ("Supporters", lambda: supporters(artistID)),
            '8': ("My posts", lambda: artistPosts(artistID, name)),
            '9': ("Write a post", lambda: writePost(artistID)),
            'd': ("Delete my artist account", lambda: deleteAccount(artistID)),
        }

    _menu("Artist dashboard", build, backKey='q', backLabel="Log out")
    print("Logged out. Goodbye!")


def recentTransactions(artistID):
    # Statement 7: rolling twelve months for the signed-in artist.
    rows = executeQuery("""
        SELECT transaction_timestamp, transaction_amount, transaction_message,
               listener_username, release_title
        FROM Transactions
        WHERE artist_ID = ? AND transaction_timestamp > datetime('now', '-12 months')
        ORDER BY transaction_timestamp DESC, transaction_id DESC
    """, (artistID,))

    _show("Transactions: past 12 months", (
        f"{escape(r[0])} | {_fmtMoney(r[1])} | {escape(r[3] or '(deleted listener)')}"
        f" | {escape(r[4] or '(deleted release)')}\n  {escape(r[2] or '(no message)')}"
        for r in rows
    ), "No transactions in the past 12 months.")


def artistReleases(artistID):
    # Statement 9: owned releases; track details are read-only here.
    rows = executeQuery("""
        SELECT release_title, release_date, release_type, release_price, release_description
        FROM MusicRelease WHERE release_artist = ? 
        ORDER BY release_date DESC, release_title
    """, (artistID,))

    row = user_choice(rows,
                      lambda r: f"{escape(r[0])} ({_fmtDate(r[1])}, "
                                f"{escape(r[2] or 'N/A')}, {_fmtMoney(r[3])})",
                      "My releases", "You have no releases yet.")
    if row is None:
        return

    tracks = executeQuery("""
        SELECT track_ID, track_title, track_length 
        FROM Track
        WHERE released_on_title = ? AND released_on_date = ? 
        ORDER BY track_ID
    """, (row[0], row[1]))

    _show(row[0], [escape(row[4] or '(no description)')] + [
        f"{escape(t[1])} ({_fmtLength(t[2])})" for t in tracks
    ])

    if tracks:
        trackCredits(tracks)


def editBio(artistID):
    # Statement 10: Update Artist Description
    bio = input("New bio (blank to clear, /cancel to return): ").strip()

    if bio == '/cancel':
        return

    executeQuery("""UPDATE Artist SET artist_bio = ? 
        WHERE artist_ID = ?""", (bio or None, artistID))
    print("[green]Bio updated.[/green]")


def adjustPrices(artistID):
    # Statement 13: increase all prices by an amount.
    rows = executeQuery("""
        SELECT release_title, release_date, release_price 
        FROM MusicRelease
        WHERE release_artist = ? 
        ORDER BY release_date, release_title
    """, (artistID,))

    if not rows:
        print("You have no releases to adjust.")
        return

    while True:
        raw = input("Price change in dollars (e.g. 1.00 or -0.50; blank to cancel): ").strip()
        if not raw:
            return
        try:
            change = Decimal(raw)
            if not change.is_finite() or abs(change) > Decimal('999.99'):
                raise ValueError
            if change != change.quantize(Decimal('0.01')):
                raise ValueError

        except (InvalidOperation, ValueError):
            print("Enter a finite amount with at most two decimal places, between -999.99 and 999.99.")
            continue

        prices = [Decimal(str(r[2])) + change for r in rows]
        if any(p < 0 for p in prices):
            print("That change would make a release price negative. Try a smaller decrease.")
            continue

        break

    _show("Price change preview", (
        f"{escape(r[0])} ({_fmtDate(r[1])}): {_fmtMoney(r[2])} -> {_fmtMoney(p)}"
        for r, p in zip(rows, prices)
    ))

    if input("Apply to all your releases? (y/N): ").strip().lower() != 'y':
        print("Price change cancelled.")
        return

    executeQuery("""
        UPDATE MusicRelease 
        SET release_price = ROUND(release_price + ?, 2)
        WHERE release_artist = ?
    """, (float(change), artistID))
    print("[green]Release prices updated.[/green]")


def collaborations(artistID):
    rows = executeQuery("""
        SELECT p.artist_name, c.artist_name, t.track_title, r.release_title, r.release_date
        FROM CollaboratingArtists AS ca
        JOIN Artist AS p ON p.artist_ID = ca.primary_artist_ID
        JOIN Artist AS c ON c.artist_ID = ca.credited_artist_ID
        JOIN Track AS t ON t.track_ID = ca.track_ID
        JOIN MusicRelease AS r ON r.release_title = t.released_on_title
                              AND r.release_date = t.released_on_date
        WHERE ca.primary_artist_ID = ? OR ca.credited_artist_ID = ?
        ORDER BY r.release_date DESC, t.track_ID, c.artist_name
    """, (artistID, artistID))

    _show("Collaborations", (
        f"{escape(r[2])} — {escape(r[3])} ({_fmtDate(r[4])})\n"
        f"  Released by {escape(r[0])}; credit: {escape(r[1])}" for r in rows
    ), "No collaborations yet.")


def repeatCollaborators(artistID):
    # Statement 24: Query against the collabs view
    rows = executeQuery("""
        WITH Pairs AS (
            SELECT MIN(primary_artist_ID, credited_artist_ID) AS artist_1,
                   MAX(primary_artist_ID, credited_artist_ID) AS artist_2,
                   COUNT(DISTINCT track_ID) AS collaboration_count
            FROM CollaboratingArtists
            WHERE primary_artist_ID = ? OR credited_artist_ID = ?
            GROUP BY artist_1, artist_2
            HAVING COUNT(DISTINCT track_ID) > 1
        )
        SELECT a.artist_name, a.artist_ID, collaboration_count
        FROM Pairs JOIN Artist AS a
          ON a.artist_ID = CASE WHEN artist_1 = ? THEN artist_2 ELSE artist_1 END
        ORDER BY collaboration_count DESC, a.artist_name, a.artist_ID
    """, (artistID, artistID, artistID))

    _show("Repeat collaborators", (
        f"{escape(r[0])} (ID: {r[1]}): {r[2]} tracks" for r in rows
    ), "No collaborators on more than one track yet.")


def supporters(artistID):
    # Statement 27: Artist supporters
    rows = executeQuery("""
        WITH ArtistFollowers AS (
            SELECT listener_username FROM ListenerFollows WHERE artist_ID = ?
        ), ArtistSupporters AS (
            SELECT listener_username FROM Transactions WHERE artist_ID = ?
        )
        SELECT listener_username FROM ArtistFollowers
        INTERSECT
        SELECT listener_username FROM ArtistSupporters
        ORDER BY listener_username
    """, (artistID, artistID))

    _show("Supporters: follow and purchase", (escape(r[0]) for r in rows),
          "No listeners both follow you and have bought your music yet.")


def writePost(artistID):
    body = input("Post body (blank to cancel): ").strip()
    if not body:
        return

    executeQuery("""
        INSERT INTO Post (post_timestamp, post_body, artist_ID)
        VALUES (datetime('now'), ?, ?)
    """, (body, artistID))

    print("[green]Post published.[/green]")


def deleteAccount(artistID):
    print("[red]Deleting your account permanently removes your releases, tracks, credits, "
          "posts, follows, and collection entries for your releases. "
          "Transaction records are retained.[/red]")

    if input(f"Type DELETE {artistID} to delete your account: ").strip() != f"DELETE {artistID}":
        print("Account deletion cancelled.")
        return

    # Statement 4: delete artist account
    executeQuery("DELETE FROM Artist WHERE artist_ID = ?", (artistID,))
    print("Artist account deleted. Logged out.")
    exit()
