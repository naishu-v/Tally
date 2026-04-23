# Personal Finance Tracker Website

An interactive finance dashboard built with Python, Flask, pandas, and matplotlib.

## Features

- Add and save income or expense transactions
- Automatically load previous transaction data from JSON
- View total income, total spending, net balance, and transaction history
- Generate category and monthly trend charts directly in the browser
- Customize the interface with multiple themes, card radius control, and layout density

## Project Structure

- `app.py` runs the Flask web app
- `tracker.py` contains the `Transaction` and `ExpenseTracker` classes
- `templates/index.html` contains the dashboard markup
- `static/styles.css` contains the visual design system
- `static/theme.js` saves and applies user theme preferences
- `transactions.json` is created automatically when transactions are saved

## Setup

1. Install dependencies:

```bash
pip install -r requirements.txt
```

2. Start the website:

```bash
python app.py
```

3. Open the local URL shown in your terminal, usually:

```bash
http://127.0.0.1:5000
```

## Notes

- Dates should be entered in `YYYY-MM-DD` format.
- Transaction type must be either `income` or `expense`.
- Amount must be greater than zero.
