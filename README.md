# Refresh

A spaced-repetition flashcard web app built with Python and NiceGUI.

## Project Description

Refresh is a flashcard application designed to help students study and remember information.
Users create decks and cards, then review them in a simple interface. Refresh uses the FSRS
spaced-repetition algorithm to decide when each card comes back, so time goes to the cards
that need it most.

## Features

- **Accounts:** sign up and log in with a username and password. Passwords are stored as bcrypt hashes, and each user's data is kept separate.
- **Decks and cards:** create and delete decks, add, edit and delete cards, search a deck, and reorder cards. Duplicate questions are blocked.
- **Deck import:** upload a text file with one card per line. Questions and answers can be separated by `|`, a tab, `,`, `;`, `::` or `:`. Blank lines and lines starting with `#` are ignored.
- **Studying:** review the cards that are due, show the answer, and rate it Again or Good. Each button shows when the card will come back.
- **Spaced-repetition settings:** change the desired retention, learning steps, relearning steps, maximum interval and fuzzing.
- **Progress and streaks:** see how many cards you studied today, how far you got in each deck, and your current and longest study streaks.
- **Profile:** view study stats, change your password or delete your account.
- **Friends:** send friend requests by username, accept or decline them, and see your friends list.
- **Leaderboard:** on the friends page, you and your friends are ranked by current study streak, then by cards reviewed.
- **Achievements:** earn badges for creating decks (1 and 5), reviewing cards (1, 50 and 100), and reaching study streaks of 3, 7 and 30 days.
- **Card clustering:** the deck page can group a deck's cards by topic, using text analysis of the questions and answers. Large groups are split into smaller ones.

## Tech Stack

| Area | Tool |
|---|---|
| Language | Python 3 |
| Web UI | [NiceGUI](https://nicegui.io) |
| Scheduling | [py-fsrs](https://github.com/open-spaced-repetition/py-fsrs) |
| Database access | SQLAlchemy (Core) |
| Database | SQLite locally, PostgreSQL in production (via psycopg 3) |
| Passwords | bcrypt |
| Card clustering | scikit-learn and NumPy |
| Tests | pytest |

## Project Structure

```
main.py                 Starts the app and registers the pages
app/
  pages/                One file per page: home, deck_details, study, friends,
                        achievements, profile, settings, login
  db.py                 Table definitions and the database engine
  auth.py               Sign up, log in, sessions, password changes
  card_schedule.py      FSRS scheduling for cards
  fsrs_settings.py      Validation and defaults for scheduler settings
  *_storage.py          Database reads and writes (decks, cards, study,
                        profile, settings, friends)
  store.py              Per-user in-memory copy of decks, progress and settings
  parsing.py            Deck file import
  progress.py, streak.py  Progress and streak helpers
  achievements.py       Badge definitions and progress toward each badge
  leaderboard.py        Ranks a user and their friends
  clustering.py         Groups a deck's cards by topic
tests/                  pytest tests
requirements.txt        Python dependencies
```

## Installation Instructions

- Install Python 3.10 or newer.
- Download or clone the Refresh repository from GitHub.
- Open the project folder in a terminal.
- Install the required packages using the command below.

```
pip install -r requirements.txt
```

## Run Instructions

After completing the installation steps, follow these instructions to run Refresh locally.

1. Open a terminal in the Refresh project folder.
2. Start the application using the following command:

```
python main.py
```

3. Open your web browser and go to http://localhost:8080.
4. Create an account on the login page. The Refresh interface appears after you sign in.

With no configuration, Refresh stores its data in a local SQLite file at `data/refresh.db`,
which is created on the first run.

## Run the Tests

The tests use pytest, which is not part of `requirements.txt`. Install it, then run:

```
pip install pytest
python -m pytest
```

Every test run uses a temporary database, so it never touches your real data.

## Configuration

Refresh is configured with environment variables. All of them are optional locally.

| Variable | What it does |
|---|---|
| `DATABASE_URL` | PostgreSQL connection string. If it is not set, the app uses a local SQLite file. |
| `PORT` | Port the web server listens on. Defaults to 8080. |
| `STORAGE_SECRET` | Secret that signs the login cookie. Set it on any server. |
| `REFRESH_LOCAL_DB_URL` | Changes the path of the local SQLite database. |
| `REFRESH_SKIP_LOGIN` | Set to `1` to skip login during development and tests. Never set it on a public server. |

## Build Instructions

Refresh is built using Python, so no separate compilation is required.
Once Python and the required packages are installed, the application is ready to run.

## Live App

https://refresh-zwch.onrender.com/

The free host puts the app to sleep when idle, so the first load can take 30 to 60 seconds.
The live app runs on Render with a PostgreSQL database on Neon.

### Using the live app

You don't need to install anything or clone the repository to use Refresh.

1. Open https://refresh-zwch.onrender.com/ in a web browser and wait for it to load.
2. Choose to sign up, then pick a username (3 to 30 letters, numbers, `_` or `.`) and a password of at least 6 characters.
3. Create a deck, then add cards one at a time or import a text file.
4. Open the deck and choose Study. Show each answer, then rate it Again or Good.
5. Use the sidebar to open your profile, settings, achievements and friends.

To try the friends features, create two accounts and send a request from one to the other by username.

## Team

Kevin Nguyen, Dagem Adamte, Abdel-Nasr Nassam, Yastene Labani and Maahin Mirza.
