# Marketing Segmentation & AI Chatbot

Graduation thesis — Customer segmentation and AI-powered marketing strategy system.

## Features

- **Customer Clustering**: Incremental KMeans with automatic optimal K search, supports incremental learning from historical data.
- **AI Enrichment**: Cluster naming, behavior description, and short-term/long-term strategy generation via OpenAI (with heuristic fallback when no API key is set).
- **RAG Chatbot**: Marketing Q&A powered by vector embeddings, conversation history, and automatic strategy updates.
- **REST API**: FastAPI server connecting to a Next.js frontend.
- **Terminal CLI**: Run the pipeline and chat directly from the command line.

## Tech Stack

- Python 3.10+, scikit-learn (MiniBatchKMeans), pandas, NumPy
- LangChain + OpenAI (gpt-4o-mini, text-embedding-3-small)
- FastAPI + Uvicorn
- PostgreSQL / SQLite (SQLAlchemy)
- Joblib (model serialization)

## Installation

```bash
# Clone the repo and cd into the directory
python -m venv .venv
.venv\Scripts\activate     # Windows
# source .venv/bin/activate  # Linux/macOS

pip install -r requirements.txt
```

Copy [.env.example](.env.example) to `.env` and fill in your configuration:

```bash
cp .env.example .env
```

## Usage

### CLI Pipeline

```bash
# Run the clustering pipeline
python main.py run --file data.csv --k 4

# Auto-detect optimal K
python main.py run --file data.csv --k 0

# Single-turn chat
python main.py chat --question "Analyze the VIP customer cluster"

# Interactive chat shell
python main.py chat-shell
```

### REST API

```bash
# Start the server
uvicorn endpoint:app --host 0.0.0.0 --port 8000 --reload
# or
python endpoint.py
```

**Endpoints:**

| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/pipeline` | Upload CSV and run clustering |
| GET | `/api/results` | Get latest clustering results |
| POST | `/api/chat` | Marketing Q&A |
| POST | `/api/strategy/update` | Update cluster strategy |
| GET | `/api/export` | Export results as Excel |
| GET | `/api/export/csv` | Download strategy CSV |
| GET | `/api/health` | Health check |

## Directory Structure

```
├── main.py          # CLI entry point
├── endpoint.py      # FastAPI server
├── AI.py            # Marketing AI service (LLM, embedding, enrichment)
├── chatbot.py       # Chatbot RAG logic
├── data.py          # Data processing (cleaning, feature engineering)
├── db.py            # Database manager (SQLAlchemy)
├── model.py         # Incremental KMeans segmenter
├── requirements.txt
├── exports/         # Batch CSV export results
└── .env.example     # Sample environment configuration
```

## Input CSV Format

The input CSV requires the following columns (column names are flexible and auto-detected):

| Required Column | Accepted Variants |
|---|---|
| Invoice | InvoiceNo, bill_no, invoice_id |
| Quantity | Qty, Qtty, Units |
| Price | UnitPrice, Amount, PricePerUnit |
| InvoiceDate | Date, TxnDate, OrderDate |
| Customer | CustomerID, CustID, customer_id |

## Fallback (no API key required)

Without `OPENAI_API_KEY`, the system still runs with:
- Heuristic cluster naming based on average profiles
- HashEmbeddings (64-dim) instead of OpenAI embeddings
- Template-based marketing strategy generation
