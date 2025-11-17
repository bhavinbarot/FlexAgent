
# -*- coding: utf-8 -*-
import streamlit as st
import pandas as pd
import numpy as np

from data_agent import ExcelLoader, QueryEngine, WorkbookContext
from time_client import get_current_time
from business_logic import DOMAIN_FUNCTIONS

st.set_page_config(page_title="Flexible Excel Agent", layout="wide")
st.title("Flexible Excel Conversational Agent (Final)")

st.sidebar.header("OpenAI Configuration")
api_key = st.sidebar.text_input(
    "OpenAI API Key",
    type="password",
    help="Your API key is stored only in this session.",
)
if not api_key:
    st.info("Enter your OpenAI API key in the sidebar to continue.")
else:
    st.sidebar.success("API key set.")

uploaded_file = st.file_uploader(
    "Upload an Excel (.xlsx)",
    type=["xlsx"],
    help="Upload an Excel file with one or more worksheets."
)

if "messages" not in st.session_state:
    st.session_state["messages"] = []
if "dfs" not in st.session_state:
    st.session_state["dfs"] = None
if "workbook_ctx" not in st.session_state:
    st.session_state["workbook_ctx"] = None
if "last_keys" not in st.session_state:
    st.session_state["last_keys"] = {}

if uploaded_file:
    if st.session_state["dfs"] is None:
        dfs, workbook_ctx = ExcelLoader.load_excel(uploaded_file, workbook_name=uploaded_file.name)
        st.session_state["dfs"] = dfs
        st.session_state["workbook_ctx"] = workbook_ctx

    dfs = st.session_state["dfs"]
    workbook_ctx: WorkbookContext = st.session_state["workbook_ctx"]

    st.success(f"Workbook '{uploaded_file.name}' loaded.")

    st.markdown("### Workbook Preview")
    for sheet_name, df in dfs.items():
        with st.expander(f"{sheet_name} (rows: {len(df)}, columns: {len(df.columns)})", expanded=False):
            st.dataframe(df, use_container_width=True, height=250)
    st.markdown("---")

    st.subheader("Sheet & Column Context")
    sheet_names = list(dfs.keys())
    selected_sheet = st.selectbox("Select sheet to annotate:", sheet_names)
    sheet_ctx = workbook_ctx.sheets[selected_sheet]
    df_selected = dfs[selected_sheet]

    sheet_desc = st.text_area(
        f"Description for sheet '{selected_sheet}'",
        value=sheet_ctx.description or "",
        help="Describe what this sheet represents."
    )
    sheet_ctx.description = sheet_desc

    rows = []
    existing_keys = set(sheet_ctx.key_columns or [])
    for col_name, col_ctx in sheet_ctx.columns.items():
        rows.append({
            "Column": col_name,
            "Description": col_ctx.description,
            "KeyColumn": col_name in existing_keys,
        })
    cols_df = pd.DataFrame(rows)
    edited_cols_df = st.data_editor(
        cols_df,
        key=f"cols_editor_{selected_sheet}",
        num_rows="fixed",
        use_container_width=True,
    )
    new_key_columns = []
    for _, row in edited_cols_df.iterrows():
        col_name = row["Column"]
        desc = row["Description"] or ""
        is_key = bool(row["KeyColumn"])
        if col_name in sheet_ctx.columns:
            sheet_ctx.columns[col_name].description = desc
        if is_key:
            new_key_columns.append(col_name)
    sheet_ctx.key_columns = new_key_columns
    workbook_ctx.sheets[selected_sheet] = sheet_ctx
    st.session_state["workbook_ctx"] = workbook_ctx

    with st.expander(f"Preview data for sheet '{selected_sheet}'", expanded=False):
        st.dataframe(df_selected, use_container_width=True, height=250)
    st.markdown("---")

    st.subheader("Chat with your data")

    for idx, msg in enumerate(st.session_state["messages"]):
        with st.chat_message(msg["role"]):
            st.write(msg["content"])
            if "result" in msg and msg["result"] is not None:
                res = msg["result"]
                if isinstance(res, (pd.DataFrame, pd.Series)):
                    st.dataframe(res, use_container_width=True)
                else:
                    st.write(res)
            if msg.get("role") == "assistant" and msg.get("code"):
                with st.expander("Edit and run generated code", expanded=False):
                    sheet_for_code = msg.get("sheet_name")
                    st.caption(f"Sheet used: {sheet_for_code}")
                    editable_code = st.text_area(
                        "Code Editor (edit and run)",
                        msg["code"],
                        key=f"code_editor_{idx}",
                        height=220,
                    )
                    if st.button("Run this code", key=f"run_code_{idx}"):
                        try:
                            if not sheet_for_code or sheet_for_code not in st.session_state["dfs"]:
                                st.error("Sheet for this code is not available anymore.")
                            else:
                                df_to_use = st.session_state["dfs"][sheet_for_code]
                                local_vars = {
                                    "df": df_to_use.copy(),
                                    "pd": pd,
                                    "np": np,
                                    "get_current_time": get_current_time,
                                }
                                for name, fn in DOMAIN_FUNCTIONS.items():
                                    local_vars[name] = fn
                                global_vars = {"__builtins__": {}}
                                exec(editable_code, global_vars, local_vars)
                                if "result" in local_vars:
                                    st.success("Execution successful. Result:")
                                    r = local_vars["result"]
                                    if isinstance(r, (pd.DataFrame, pd.Series)):
                                        st.dataframe(r, use_container_width=True)
                                    else:
                                        st.write(r)
                                else:
                                    st.warning("Code executed, but no variable named 'result' was produced.")
                        except Exception as e:
                            st.error(f"Execution error: {e}")

    user_input = st.chat_input("Ask a question about your Excel data (or time)...")

    if user_input:
        st.session_state["messages"].append({"role": "user", "content": user_input})
        with st.chat_message("user"):
            st.write(user_input)

        engine = QueryEngine(api_key=api_key)

        with st.chat_message("assistant"):
            with st.spinner("Thinking..."):
                response = engine.answer_question(
                    question=user_input,
                    workbook_ctx=workbook_ctx,
                    dfs=dfs,
                    memory_keys=st.session_state.get("last_keys") or None,
                )
                if response.get("error"):
                    error_text = f"Error: {response['error']}"
                    st.write(error_text)
                    if response.get("code"):
                        st.write("Generated code (may contain error):")
                        st.code(response["code"], language="python")
                    if response.get("df_preview"):
                        st.write("DataFrame preview used during failure:")
                        st.dataframe(pd.DataFrame(response["df_preview"]))
                    st.session_state["messages"].append(
                        {
                            "role": "assistant",
                            "content": error_text,
                            "result": None,
                            "code": response.get("code"),
                            "sheet_name": response.get("sheet_name"),
                        }
                    )
                else:
                    sheet_name = response["sheet_name"]
                    code = response["code"]
                    result = response["result"]
                    answer_text = f"Using sheet: '{sheet_name}'. Here is the result:"
                    st.write(answer_text)
                    if isinstance(result, (pd.DataFrame, pd.Series)):
                        st.dataframe(result, use_container_width=True)
                    else:
                        st.write(result)

                    last_keys = {}
                    sheet_ctx_for_result = workbook_ctx.sheets.get(sheet_name)
                    if sheet_ctx_for_result and sheet_ctx_for_result.key_columns:
                        if isinstance(result, pd.DataFrame) and not result.empty:
                            first_row = result.iloc[0]
                            for col in sheet_ctx_for_result.key_columns:
                                if col in first_row.index:
                                    last_keys[col] = first_row[col]
                        elif isinstance(result, pd.Series):
                            if result.name in sheet_ctx_for_result.key_columns and len(result) > 0:
                                last_keys[result.name] = result.iloc[0]
                    if last_keys:
                        last_keys["__sheet_name"] = sheet_name
                        st.session_state["last_keys"] = last_keys

                    st.session_state["messages"].append(
                        {
                            "role": "assistant",
                            "content": answer_text,
                            "result": result,
                            "code": code,
                            "sheet_name": sheet_name,
                        }
                    )
else:
    st.info("Upload an Excel file to begin chatting with your data.")
