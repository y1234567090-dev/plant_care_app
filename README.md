# Plant Care Tracker

A plant watering tracker in two parts:

- **Web demo** (React + Vite): plants, watering schedule, CSV import/export, and a simulated terminal. Users sign in, and their plants are saved in a database through the API in `server/`.
- **Python command-line app** (`python/`): the same core features, saved in SQLite.

The web demo does not run the Python code, and its "Azure backups" tab is a simulation: nothing is uploaded.

## Run the web demo

    npm install
    npm run dev

Build for hosting with `npm run build`; the output is in `dist/`.

## Run the Python app

    cd python
    python main.py

## Backups

    pip install -r requirements.txt

- `python azure_backup.py` uploads to a local Azurite emulator (start Azurite first).
- `python azurebackup.py` uploads to Azure Blob Storage. Set `AZURE_STORAGE_CONNECTION_STRING` first, and create a container named `plant-care-backups`.

## API server (`server/`)

    cd server
    pip install -r requirements.txt
    ALLOW_SQLITE=1 JWT_SECRET=local-testing-secret-at-least-32-chars python app.py

In production, set `DATABASE_URL` (Azure Database for PostgreSQL), `JWT_SECRET` and `ALLOWED_ORIGIN` (see `.env.example`), and start it with `gunicorn app:app`. The website needs `VITE_API_URL` set to the API address when it is built.
