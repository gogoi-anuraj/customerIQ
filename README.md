# CustomerIQ: Customer Churn Intelligence Platform

CustomerIQ helps an online retailer see which customers are about to stop ordering, why, and which of them to contact. It also answers business questions in plain English. It is built on two years of real transactions, about 1 million invoice lines.

![Customer risk page](docs/images/customer_risk.png)

## What it does

- **Predicts churn** for a shop with no subscriptions, where customers simply go quiet
- **Explains each prediction** with SHAP, in plain English
- **Plans outreach** by combining risk with how much each customer spends
- **Answers questions** by writing safe SQL and searching the project's own documents, and understands follow-ups such as "And in Germany?"

## Results

**Churn model**, tested once on 31 August 2011, a period it never saw during training or tuning:

| | Recency rule | XGBoost |
|---|---|---|
| ROC-AUC | 0.657 | 0.771 (95% interval 0.753 to 0.789) |
| PR-AUC | 0.543 | 0.644 |

Of the customers marked high risk, 69% churned, against 20% of those marked low risk.

**Retention planner:** contacting 200 customers chosen by risk x spend covers about £138,000 of at-risk spend. Choosing the 200 highest spenders covers about £80,000. At-risk spend is not money saved, because the data has no record of contacting customers.

**Assistant:** version A knows only the database tables. Version B also searches the project's documents before it answers.

| | Version A | Version B |
|---|---|---|
| **Held-out questions: correct data answers** | 11 of 15 | **15 of 15** |
| Held-out questions: explanations given | 1 of 5 | 4 of 5 |
| Development questions: correct data answers | 22 of 23 | 23 of 23 |
| Hard questions: correct data answers | 3 of 10 | 9 of 10 |
| Valid questions refused by mistake, all sets | 5 of 58 | 0 of 58 |
| Requests refused when they should be, all sets | 7 of 7 | 7 of 7 |

The held-out result is the fair one. Version B was improved once, after looking at its mistakes on the other two sets, and was frozen before the held-out questions were run. Model: gemini-3.5-flash-lite.

**Follow-up questions:** in 10 short test conversations, the assistant answered 10 of 10 follow-ups correctly, against 3 of 10 when it could not see the conversation. The earlier answers in each conversation were fixed, so this tests only whether the follow-up is understood.

![Retention planner](docs/images/retention_planner.png)

## How it works

```text
Excel file -> clean -> MySQL -> features in SQL -> model + SHAP
                         |                            |
                         |<------- predictions -------+
                         v
                      FastAPI  <->  Assistant (Gemini, SQL check, document search)
                         |
                         v
                     Streamlit
```

Built with Python, MySQL, scikit-learn, XGBoost, SHAP, FastAPI, Streamlit, Gemini and ChromaDB.

## What I learned

- **The data had traps.** The two Excel tabs repeat nine days, which would have counted 22,523 rows twice. Refunds typed in by hand were hidden under a "Manual" code for 255 customers. That was found after the first test run, so the data was corrected and the same model was tested again: ROC-AUC moved from 0.7703 to 0.7705.
- **Churn is seasonal.** It ranges from 38% to 62% because shops stock up before Christmas. Predictions are adjusted with last year's rate for the same month.
- **Churned does not mean lost.** About 63% of customers labelled as churned in May 2010 ordered again later.
- **Simple rules nearly matched K-Means** for customer segments. Both versions are kept.
- **The assistant's SQL was good, but it did not know the business.** Its typical mistake was counting cancellations as orders. Giving it the project's definitions fixed most of these.
- **Document search was not free of side effects.** One question about net spend, which version A got right, went wrong in version B.
- **My first search score was too generous.** It checked that the right document was found, not the right passage, and hid a real miss.

## Limits

- The data is from 2009 to 2011 and from one gift shop, so the results do not carry over to a business today.
- The project cannot show that contacting customers works. That needs an experiment.
- The assistant's test is small: with 15 of 15 correct, the true accuracy could still be about 80%. The questions and the documents were written for the same project, which favours version B.
- Explanations are checked by looking for key words, which is a rough test.

## Setup

You need **Python 3.12 or newer** and **MySQL 8.4**.

### 1. Create the Python environment

Open a terminal in this folder.

Windows (PowerShell):

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Mac or Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

If PowerShell blocks the second command, run `Set-ExecutionPolicy -Scope Process RemoteSigned` and try again.

### 2. Create the database

1. Open `database/create_user.sql` in MySQL Workbench, connected as `root`.
2. Replace `choose_a_password` with a password of your own.
3. Run the whole file.

Do not save your password in that file.

### 3. Add your password

Make a copy of `.env.example` named `.env`, then fill in `DB_PASSWORD`. If the password contains `#` or spaces, put it inside double quotes.

### 4. Load the data

```bash
python -m etl.download
python -m etl.clean
python -m etl.load
python -m etl.quality_checks
```

The last command should end with `All checks passed.`

### 5. Build the churn labels

```bash
python -m etl.build_labels
```

It should end with `Labels complete.`

### 6. Build features, compare models and create segments

```bash
python -m ml.features
python -m ml.validate
python -m segmentation.segment
```

### 7. Train the final model and score customers

```bash
python -m ml.train
python -m ml.predict
```

### 8. Run the tests

```bash
pytest
```

### 9. Open the notebooks

```bash
jupyter notebook
```

Open the `notebooks` folder in the browser page that appears, and start with `01_eda.ipynb`.

### 10. Start the API and dashboard

Use two terminals, both in this folder with the virtual environment active.

Terminal 1:

```bash
uvicorn api.main:app
```

Terminal 2:

```bash
streamlit run dashboard/app.py
```

- Dashboard: http://localhost:8501
- API documentation: http://127.0.0.1:8000/docs

Press `Ctrl + C` in each terminal to stop them.

### 11. Set up the assistant

1. Build the tables it may read: `python -m etl.build_assistant_tables`
2. In MySQL Workbench, as `root`, open `database/create_assistant_user.sql`, choose a new password in both places and run the whole file.
3. Add these to `.env`:

```
DB_ASSISTANT_USER=customeriq_assistant
DB_ASSISTANT_PASSWORD=the password you just chose
GEMINI_API_KEY=your key from Google AI Studio
GEMINI_MODEL=gemini-3.5-flash-lite
```

4. Ask a question: `python -m assistant.assistant "Which month had the highest sales?"`

The first question downloads a small language model for document search (about 80 MB). After changing anything in `assistant/docs`, the search index updates itself.

To score the assistant:

```bash
python -m evaluation.run_assistant_eval --retrieval
python -m evaluation.run_assistant_eval --version A --split held_out
python -m evaluation.run_assistant_eval --version B --split held_out
python -m evaluation.compare_versions
```

The other question sets are `--split dev` and `--split hard`. Follow-up questions have their own test: `python -m evaluation.run_conversation_eval`.

## How the assistant is kept safe

1. **Database account:** it can only read seven approved tables and views. It cannot change anything.
2. **Query check:** only a single `SELECT` on approved tables is allowed.
3. **Limits:** at most 100 rows and 5 seconds per query.
4. **Log:** every question and query is saved in `assistant_query_log`.

## How follow-up questions work

A follow-up is first rewritten as a complete question, using the last three turns. "And in Germany?" becomes "How many orders were placed by customers in Germany in 2010?". The complete question then goes through the same steps and safety checks as any other, and the page shows how it was understood. A first question skips this step, so the results above still apply. The API does not store conversations: the page sends the recent turns, and they are gone when it is closed. The query log keeps each question, but not the conversation.

## How churn is defined

An active customer ordered in the last 180 days. They have churned if they place no order in the next 90 days. Many of these customers do order again later, so the label means "will not order in the next 90 days", not "lost for ever".

## Folders

| Folder | Contents |
|---|---|
| `etl/` | Downloads, cleans, loads and checks the data |
| `database/` | Tables, views, churn rule and database account |
| `notebooks/` | Data exploration and the churn definition |
| `ml/` | Features, time-based splits and models |
| `api/` | FastAPI backend |
| `assistant/` | SQL assistant: prompts, query check and Gemini client |
| `dashboard/` | Streamlit dashboard. It reads everything through the API |
| `retention/` | Chooses which customers to contact |
| `segmentation/` | K-Means segments and the simple-rule version |
| `evaluation/` | Saved results, and the 65 questions used to score the assistant |
| `models/` | Saved models. Not uploaded to GitHub |
| `tests/` | Tests for the cleaning, churn and feature rules, the planner, the API and the assistant |
| `data/` | Data files. Not uploaded to GitHub |

## Data source

Chen, D. (2012). Online Retail II [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C5CG6D

Licensed under CC BY 4.0. This project cleans the data and splits it into related tables.