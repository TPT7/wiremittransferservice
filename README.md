# Wiremit Transfer Service

FastAPI service backed by SQLite. The database is a file and  not a separate server.
Docker Compose initializes it with `schema.sql` and `sample_data.sql` and stores it in a persistent named volume.

## Start with Docker

```sh
docker compose up --build
```

The web page is available at `http://localhost:8501`, and the API at
`http://localhost:8000`; its health endpoint is `http://localhost:8000/health`.
Compose initializes the database only when the volume is empty, so restarting
the service preserves data. To recreate the sample database, run
`docker compose down -v` before starting it again.

SQLite has no database password. Keep real credentials out of 
`.env` is ignored by Git.

## Run locally

```sh
python -m pip install -r requirements.txt
python database/init_db.py
uvicorn main:app --reload
```

Run `python database/init_db.py` again to add the transfer-query indexes and
migrate older `CANCELED` statuses to `CANCELLED`; existing rows are preserved.

Set `WIREMIT_DB_PATH` to choose another SQLite file. The default is
`wiremit.db` beside the application.

In another terminal, start the page with `streamlit run app.py`. By
default it connects to `http://localhost:8000`; set `WIREMIT_API_URL` to use a
different API address.

## Run tests

```sh
python -m unittest discover -v
```

The tests use temporary databases and do not modify the local or Docker database.

## Focus and next steps

I focused mainly on the backend validating transfers, enforcing data integrity in SQLite and testing the API and fee calculation. SQLite allows the system to run locally while Docker provides a repeatable setup.

Next I would add authentication and pagination and then migrate to PostgreSQL with versioned database migrations and production monitoring.

