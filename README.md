# Plant Care Tracker

A plant watering tracker in two parts:

- **Web demo** (React + Vite): plants, watering schedule, CSV import/export, and a simulated terminal. Data is saved in your browser.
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
