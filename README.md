# Music Distribution Database

The Music Distribution Database is a CLI which allows users to upload, purchase, and listen to music, make posts, and view statistics about their music. 
This project was completed as part of the University of California, Merced's CSE 111 "Database Systems" course.

## Usage

To use the application, ensure the following packages are installed either in your global python path or in a virtual environment:

```
Package        Version
-------------- -------
markdown-it-py 4.3.0
mdurl          0.1.2
pip            26.2.2
Pygments       2.21.0
rich           15.0.0
```

Either download the given `Checkpoint2-dbase.sqlite3`, or create a new empty sqlite3 database, then run the following:

```
$ sqlite3 path/to/db.sqlite3 < schema.sql
$ sqlite3 path/to/db.sqlite3 < populateData.sql
```

The database should now be well populated. To run the application, finally run the following:

```
# python start.py path/to/db.sqlite3
```
