import sqlite3
from sqlite3 import Error

# Set by start.py before queries are executed.
database = None

def openConnection(_dbFile):
    """
    Opens the connection to the database and enforces primary keys
    Returns a connection to the database
    """
    if _dbFile is None:
        raise RuntimeError("No database configured. Run python start.py path/to/db.")
    conn = None
    try:
        conn = sqlite3.connect(_dbFile)
        conn.execute("PRAGMA foreign_keys = ON;")
    except Error as e:
        raise(e)

    return conn

def closeConnection(_conn, _dbFile):
    """
    Closes the connection to the database
    """
    try:
        _conn.close()
    except Error as e:
        raise(e)

def executeQuery(query, parameters = ()):
    """
    Sample Usage:
    executeQuery('SELECT post_timestamp as Timestamp, post_body as BodyFROM Post WHERE artist_ID = :ID;', {'ID': 1})
    executeQuery('SELECT post_timestamp as Timestamp, post_body as BodyFROM Post WHERE artist_ID = ?;', (1,))
    Output:
    A 1D array containing the output table as tuples
    """
    _conn = openConnection(database)
    curr = _conn.cursor()

    try:
        curr.execute(query, parameters)
        ret = curr.fetchall()
        _conn.commit()
    except Error as e:
        _conn.rollback()
        raise(e)
    finally:
        closeConnection(_conn, database)
    

    return ret

def executeBulkRead(query, parameters = ()):
    """
    Sample Usage:
    executeBulkRead('SELECT post_timestamp as Timestamp, post_body as BodyFROM Post WHERE artist_ID = ? AND artist_genre = ?;', [(1, pop), (2, experimental)])
    Output:
    A 2D array containing the output table of each query as tuples
    """
    _conn = openConnection(database)
    curr = _conn.cursor()

    try:
        curr.execute("PRAGMA query_only = ON;") # Ensures the query is only used for reads
        ret = []
        for values in parameters:
            curr.execute(query, values)
            ret.append(curr.fetchall())
        curr.execute("PRAGMA query_only = OFF;") # Resets the database state to allow execution
    except Error as e:
        raise(e)
    finally:
        closeConnection(_conn, database)
    
    return ret


def executeBulkWrite(query, parameters=()):
    """
    Sample Usage:
    executeBulkWrite('UPDATE Post SET post_body = ? WHERE artist_ID = ?;', [('Hello', 1), ('New post', 2)])

    Returns the total affected row count.
    """

    _conn = openConnection(database)
    curr = _conn.cursor()

    try:
        curr.executemany(query, parameters)
        ret = curr.rowcount
        _conn.commit()
    except Error as e:
        _conn.rollback()
        raise(e)
    finally:
        closeConnection(_conn, database)

    # returns row count to verify correctness
    return ret
