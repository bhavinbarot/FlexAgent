
# Flexible Excel Agent (Final Project)

Features:
- Chat with any uploaded Excel workbook
- Uses OpenAI to translate questions → pandas code
- Supports pronoun-aware memory (e.g., "his", "this client")
- Domain helper functions (e.g., compute_age_from_df)
- Reads a DataDefinition sheet to auto-define column descriptions and key columns
- Editable & runnable generated code in the UI
- External API demo via time_client.get_current_time

## Requirements

- Python 3 (use `python3`)
- A valid OpenAI API key

## Setup & Run

```bash
python3 -m venv venv
source venv/bin/activate      # macOS / Linux
# or on Windows:
# venv\Scripts\activate

pip install -r requirements.txt
streamlit run app.py
```

Then:

1. Open the URL shown (usually http://localhost:8501)
2. Enter your OpenAI API key in the sidebar
3. Upload an Excel file (.xlsx)
4. If present, a sheet named **DataDefinition** will be used to populate:
   - Column descriptions
   - Key columns (KeColumn = TRUE)
5. Ask questions about your data.
6. For any answer, expand **"Edit and run generated code"**, tweak the code, and click **"Run this code"**.
