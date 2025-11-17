
"""Business logic, synonyms, pronouns, and domain helper methods."""
from datetime import datetime

# Example synonyms for business terms.
SYNONYMS = {
    "medical": ["med", "medicare", "health", "medical deduction"],
}

# Pronouns / phrases that should refer back to the last key entity.
PRONOUN_REFERENCES = [
    "his",
    "her",
    "their",
    "that person",
    "that client",
    "this client",
    "this person",
    "the same client",
    "the same person",
    "same client",
    "same person",
]

# How human terms map to codes in specific columns.
COLUMN_MAPPINGS = {
    "Deduction Code": {
        "Medical": "MED",
        "MEDICAL": "MED",
        "Health": "MED",
    }
}

def get_business_context_text() -> str:
    lines = []
    lines.append("Business rules and mappings:")
    lines.append("1) Synonyms for canonical business terms:")
    for canonical, syns in SYNONYMS.items():
        lines.append(f"   - '{canonical}' can also be referred to as: {syns}")
    lines.append("2) Column value mappings:")
    for col, mapping in COLUMN_MAPPINGS.items():
        lines.append(f"   - In column '{col}', use these normalized values: {mapping}")
    lines.append(
        "3) When generating filters, if the user mentions a business term like 'medical', "
        "you should often map it to the appropriate code (e.g., 'MED') when filtering on the "
        "related column (e.g., 'Deduction Code')."
    )
    lines.append(
        "4) Do NOT compare dataframe columns to literal pronouns such as 'his', 'her', "
        "'this client', etc. Instead, resolve them using the stored key column values "
        "from conversation memory (e.g., DisplayName, ClientName, EID)."
    )
    lines.append(
        "5) For age-related questions like 'How old is Chatur?', prefer to call the "
        "domain helper compute_age_from_df(df, person_name) instead of writing raw "
        "datetime logic."
    )
    return "\n".join(lines)

def normalize_value_for_column(column_name: str, value: str) -> str:
    if not isinstance(value, str):
        return value
    mapping = COLUMN_MAPPINGS.get(column_name)
    if not mapping:
        return value
    if value in mapping:
        return mapping[value]
    lower = value.lower()
    for k, v in mapping.items():
        if k.lower() == lower:
            return v
    return value

def compute_age_from_df(
    df,
    person_name: str,
    column_display: str = "DisplayName",
    column_birthdate: str = "Birthdate",
):
    """Compute age for a given person name using df[column_display] + df[column_birthdate]."""
    if column_display not in df.columns or column_birthdate not in df.columns:
        return f"Required columns '{column_display}' or '{column_birthdate}' not found in dataframe."
    row = df.loc[df[column_display] == person_name]
    if row.empty:
        return f"No record found for: {person_name}"
    birthdate = row.iloc[0][column_birthdate]
    if not hasattr(birthdate, "year"):
        return f"Invalid birthdate value for: {person_name}"
    today = datetime.now()
    age = (
        today.year
        - birthdate.year
        - ((today.month, today.day) < (birthdate.month, birthdate.day))
    )
    return age

DOMAIN_FUNCTIONS = {
    "compute_age_from_df": compute_age_from_df,
}
