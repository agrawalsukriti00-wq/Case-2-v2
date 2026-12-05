# Ask Your Spend

Procurement managers ask about their spend in plain English and get a verified answer. Everything is in `app.py`,
and the Scorpio Q3 sample is built in.

## Run

```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

Run it from this folder, so the light theme in `.streamlit/config.toml` is picked up. It opens at http://localhost:8501.

## Using the app

- **Ask:**
  - Click a suggested question or type your own.
  - Each answer shows:
    - the raw-file answer, struck through, when it was wrong, and why
    - the cleaned answer, with a Verified tick
    - the cleaning applied
    - an amber box when a pending item would change the answer
  - **Sources** opens the rows behind the answer as a spreadsheet, with the formula, the second check and the pandas code.
- **Approval queue:** approve or reject each flagged problem, or change the FX rate. Every answer updates straight away.
- **Data file**, in the sidebar: upload a new CSV or Excel file. The data check runs again and fills the approval queue.

## Optional

- **Language model.** Set `ANTHROPIC_API_KEY` or `OPENAI_API_KEY` before starting and the model reads the questions. Without a key, the app reads them itself and works offline.
- **Settings:**
  - `AYS_WORKSPACE`: where data versions and the audit log are kept. The default is `./ays_workspace`.
  - `AYS_REVIEWER`: the default approver name.
- **Tests:** `pip install pytest && pytest test_app.py`
