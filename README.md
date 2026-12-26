# Job Application Tracker API
![Tests](https://github.com/shreeshantjindam-spec/job-tracker/actions/workflows/tests.yml/badge.svg)

A REST API to record and manage job applications, built with FastAPI and SQLite.

## Features
- Create, view, update and delete applications
- Filter applications by status
- Input validation
- Interactive API docs at `/docs`
- User registration and login with hashed passwords
- Expiring access tokens (valid for 1 day)
- Each user can access only their own applications
- Web interface to sign up, log in and manage applications

## Run it locally (Windows, Python 3.8)
```
py -3.8 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
fastapi dev main.py
```
Then open http://127.0.0.1:8000/docs

## Endpoints
| Method | Path | Purpose |
|---|---|---|
| GET | /health | Check the server is running |
| POST | /applications | Add an application |
| GET | /applications | List applications |
| PATCH | /applications/{app_id} | Update an application |
| DELETE | /applications/{app_id} | Delete an application |
| POST | /register | Create an account |
| POST | /login | Get an access token |
