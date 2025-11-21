# Venture-Mentor Matching Application

## Overview

This application enables investment managers and commercialization managers to upload venture profile documents and run an AI-powered matching algorithm to connect ventures with suitable mentors. The system processes documents (PDF, DOCX, TXT, JSON), generates structured venture profiles, computes semantic similarities, and produces downloadable match reports and dashboards.

## How to Access (Production)

You can access the deployed application at:

👉 [https://roi-drafter.develop.sydney.edu.au/](https://roi-drafter.develop.sydney.edu.au/)

## Running Locally with Docker

To run the application (including the database) with Docker CLI:

```
docker compose up
```

You can then view the application from [http://127.0.0.1:8000](http://127.0.0.1:8000)

## Running the Flask Application Directly

First, [set up your environment](https://docs.python.org/3/library/venv.html) if you need to.

Install dependencies with:
```
pip3 install -r requirements.txt
```

Then, to run the Flask application in debug mode:
```
python3 app.py
```

The app will be available at [http://127.0.0.1:8000](http://127.0.0.1:8000)

---

For more details, see the main project README or contact the development team.