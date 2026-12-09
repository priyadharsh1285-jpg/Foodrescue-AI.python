# FoodRescue AI (Python / Flask version)

Surplus food donation website with a Python backend and SQLite database.

## Features
- Donor registration saved in the database (hotel, function or home)
- Organization registration (NGOs, orphanages, old-age homes, charities)
- Python matching: nearest organization whose food need fits the quantity
- Donor delivery or organization pickup choice
- Donation status saved per donation ID (status steps are simulated by time)
- Admin page at /admin (password protected)

## Run on your computer
1. Install Python 3.9 or newer
2. `pip install -r requirements.txt`
3. `python app.py`
4. Open http://127.0.0.1:5000

## Admin page
Open /admin. Default login is `admin` / `admin123`. Change it before publishing:
- Windows: `set ADMIN_PASSWORD=YourStrongPassword`
- Linux/Mac: `export ADMIN_PASSWORD=YourStrongPassword`

## Run with Docker
1. `cp .env.example .env` and set a strong `ADMIN_PASSWORD`
2. `docker compose up -d --build`
3. Open http://localhost:8000 (admin at /admin)

The SQLite database is stored in the `foodrescue-data` Docker volume, so it survives restarts and rebuilds.

## Publish as an official website (VPS + domain + HTTPS)
1. Get a small Linux server (AWS Lightsail, DigitalOcean, Oracle Free Tier...) and install Docker.
2. Point your domain's A record to the server IP.
3. On the server: `git clone <your-repo-url> && cd foodrescue-ai`
4. `cp .env.example .env` and set `ADMIN_PASSWORD` and `DOMAIN`
5. `docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build`

Caddy fetches and renews the HTTPS certificate automatically. Update later with `git pull` and the same command.
GitHub Pages cannot run Python, so GitHub is only for the code; the server runs the site.

## Limits
- Sample organizations are fictional
- Distance is a straight-line estimate, not a road route
- No donor login yet, and no real SMS or live delivery tracking
## Live website
https://foodrescue-ai-python.onrender.com/
