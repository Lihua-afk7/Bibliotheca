# Bibliotheca 📚

A lightweight library management system built with Flask and SQLite.

## Features

- 📖 Add, view, and remove books
- 👤 Register and manage members
- 🔄 Issue and return books
- ⚠️ Overdue tracking with fine calculation (₹5/day)
- 📊 Live dashboard with stats

## Setup

```bash
pip install -r requirements.txt
python app.py
```

Then open http://localhost:5000

## Structure

Bibliotheca/
├── app.py              # Flask routes + SQLite logic
├── templates/
│   └── index.html      # Frontend
├── requirements.txt
└── .gitignore


## Notes

- Database (`library.db`) is created automatically on first run
- Comes pre-seeded with sample books and members
