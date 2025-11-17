
import json
from typing import Dict, Any, Optional

import numpy as np
import pandas as pd
from openai import OpenAI

from .data_models import WorkbookContext
from business_logic import (
    get_business_context_text,
    PRONOUN_REFERENCES,
    DOMAIN_FUNCTIONS,
)
from time_client import get_current_time

class QueryEngine:
    """Build prompts, call OpenAI, execute generated pandas code."""

    def __init__(self, api_key: str):
        self.client = OpenAI(api_key=api_key)

    def build_schema_summary(self, workbook_ctx: WorkbookContext) -> str:
        lines = [f"Workbook: {workbook_ctx.workbook_name}"]
        if workbook_ctx.description:
            lines.append(f"Workbook description: {workbook_ctx.description}")
        for sheet_name, sheet_ctx in workbook_ctx.sheets.items():
            lines.append(f"\nSheet: {sheet_name}")
            if sheet_ctx.description:
                lines.append(f"  Description: {sheet_ctx.description}")
            if sheet_ctx.key_columns:
                lines.append(f"  Key columns: {sheet_ctx.key_columns}")
            lines.append("  Columns:")
            for col_name, col_ctx in sheet_ctx.columns.items():
                desc = f": {col_ctx.description}" if col_ctx.description else ""
                lines.append(f"    - {col_name}{desc}")
        return "\n".join(lines)

    def _ask_model_for_code(
        self,
        question: str,
        workbook_ctx: WorkbookContext,
        dfs: Dict[str, pd.DataFrame],
        memory_keys: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:

        schema_summary = self.build_schema_summary(workbook_ctx)
        sheet_names = list(dfs.keys())

        memory_text = ""
        if memory_keys:
            mem_sheet = memory_keys.get("__sheet_name")
            kv_pairs = {k: v for k, v in memory_keys.items() if k != "__sheet_name"}
            if kv_pairs:
                memory_text = (
                    "Conversation memory from previous answer:\n"
                    f"- Last sheet used: {mem_sheet}\n"
                    f"- Last key column values: {kv_pairs}\n\n"
                    "IMPORTANT: If the user refers to pronouns or phrases such as "
                    f"{PRONOUN_REFERENCES}, you MUST interpret them using these key values.\n"
                    "For example, if DisplayName='Akbar' is stored and the user says 'his', "
                    "you must use DisplayName='Akbar' in your filters instead of comparing to the literal 'his'.\n"
                    "Do NOT compare dataframe columns to literal pronouns such as 'his', 'her', 'this client', etc.\n"
                )

        business_context = get_business_context_text()

        domain_helpers_desc = (
            "You also have access to the following domain helper functions in your code:\n"
            "- compute_age_from_df(df, person_name):\n"
            "    Safely computes the age of the person identified by 'person_name', using df['DisplayName'] "
            "and df['Birthdate'] by default. Prefer to use this for questions like 'How old is X?'.\n"
        )

        prompt = f"""
You are an assistant that translates natural language questions into Python pandas code.

You have ONE pandas DataFrame named df, which will correspond to ONE sheet that you must choose.

Available sheets:
{sheet_names}

Schema and context:
{schema_summary}

Business logic (use this when interpreting user terms and mapping them to codes):
{business_context}

{domain_helpers_desc}

{memory_text}
User question:
{question}

You also have access to a helper function:
- get_current_time(timezone: str) -> dict  (imported from time_client)

If the user's question is about current time or time in a timezone, call get_current_time()
appropriately and set `result` to the returned value (or a useful subset of it).

If the question is about someone's age (e.g. 'How old is Chatur?'), you SHOULD use
compute_age_from_df(df, "Chatur") or similar, instead of hand-writing datetime logic.

Your job:
1. Decide which ONE sheet is most relevant, if any. The sheet_name MUST be exactly one of: {sheet_names}
   - If the question is purely about time (e.g. current time in some timezone), you may still choose any sheet,
     but your code will primarily use get_current_time() instead of df.
2. Assume df is that sheet's DataFrame.
3. Write Python pandas code that:
   - Uses only df, pandas (pd), numpy (np), compute_age_from_df, and get_current_time() operations.
   - Assigns the final answer to a variable named `result`.
   - Does NOT import anything, does NOT read/write files, and does NOT access network directly
     (get_current_time handles network if needed).
4. When using pronouns like those listed, expand them using the stored key column values instead of using them literally.

You MUST return ONLY valid JSON with this exact structure and nothing else:

{{
  "sheet_name": "<exact_sheet_name_from_the_list>",
  "code": "<python_code_that_assigns_to_result>"
}}
"""

        response = self.client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {
                    "role": "system",
                    "content": "You are a precise pandas code generator. You always return valid JSON only."
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0.0,
        )

        raw = response.choices[0].message.content.strip()

        try:
            data = json.loads(raw)
        except Exception as e:
            raise ValueError(
                f"Failed to parse model JSON. Error: {e}\n"
                f"Raw model output:\n{raw}\n"
            )

        if "sheet_name" not in data or "code" not in data:
            raise ValueError(f"Model JSON missing required keys 'sheet_name' or 'code'. Got: {data}")

        return data

    def _execute_code(self, df: pd.DataFrame, code: str) -> Any:
        local_vars: Dict[str, Any] = {
            "df": df.copy(),
            "pd": pd,
            "np": np,
            "get_current_time": get_current_time,
        }
        for name, fn in DOMAIN_FUNCTIONS.items():
            local_vars[name] = fn
        global_vars = {"__builtins__": {}}
        try:
            exec(code, global_vars, local_vars)
        except Exception as e:
            raise RuntimeError(f"Error executing generated code: {e}\nCode:\n{code}")
        if "result" not in local_vars:
            raise RuntimeError(f"Generated code did not define 'result'. Code:\n{code}")
        return local_vars["result"]

    def answer_question(
        self,
        question: str,
        workbook_ctx: WorkbookContext,
        dfs: Dict[str, pd.DataFrame],
        memory_keys: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        try:
            model_output = self._ask_model_for_code(question, workbook_ctx, dfs, memory_keys)
        except Exception as e:
            return {
                "error": str(e),
                "sheet_name": None,
                "code": None,
                "result": None,
            }

        sheet_name = model_output.get("sheet_name")
        code = model_output.get("code")

        if sheet_name not in dfs:
            return {
                "error": f"Model selected invalid sheet: {sheet_name}. Available: {list(dfs.keys())}",
                "sheet_name": sheet_name,
                "code": code,
                "result": None,
            }

        df = dfs[sheet_name]

        try:
            result = self._execute_code(df, code)
        except Exception as e:
            preview = df.head(20).to_dict()
            return {
                "error": f"Error executing generated code: {e}",
                "sheet_name": sheet_name,
                "code": code,
                "result": None,
                "df_preview": preview,
            }

        return {
            "error": None,
            "sheet_name": sheet_name,
            "code": code,
            "result": result,
        }
