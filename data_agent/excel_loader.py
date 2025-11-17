
from typing import Dict, Tuple
import pandas as pd
from .data_models import WorkbookContext, SheetContext, ColumnContext

class ExcelLoader:
    """Load Excel into dfs + WorkbookContext, apply DataDefinition if present."""

    @staticmethod
    def load_excel(file, workbook_name: str = "uploaded_workbook") -> Tuple[Dict[str, pd.DataFrame], WorkbookContext]:
        xls = pd.ExcelFile(file)
        dfs: Dict[str, pd.DataFrame] = {}
        workbook_ctx = WorkbookContext(workbook_name=workbook_name)

        # First pass: load all sheets
        for sheet in xls.sheet_names:
            df = xls.parse(sheet)
            dfs[sheet] = df
            sheet_ctx = SheetContext(sheet_name=sheet)
            for col in df.columns:
                sheet_ctx.columns[str(col)] = ColumnContext(name=str(col))
            workbook_ctx.sheets[sheet] = sheet_ctx

        # Second pass: parse DataDefinition if present
        if "DataDefinition" in dfs:
            dd = dfs["DataDefinition"]
            required_cols = {"WorksheetName", "ColumnName", "ColumnDescription", "KeColumn"}
            if required_cols.issubset(set(dd.columns)):
                for _, row in dd.iterrows():
                    ws_name = row["WorksheetName"]
                    col_name = row["ColumnName"]
                    col_desc = row.get("ColumnDescription", "")
                    ke_flag = row.get("KeColumn", False)

                    if ws_name not in workbook_ctx.sheets:
                        continue

                    sheet_ctx = workbook_ctx.sheets[ws_name]

                    if col_name not in sheet_ctx.columns:
                        sheet_ctx.columns[col_name] = ColumnContext(name=col_name)

                    sheet_ctx.columns[col_name].description = str(col_desc) if isinstance(col_desc, str) else ""

                    is_key = False
                    if isinstance(ke_flag, bool):
                        is_key = ke_flag
                    elif isinstance(ke_flag, (int, float)):
                        is_key = bool(ke_flag)
                    elif isinstance(ke_flag, str):
                        is_key = ke_flag.strip().upper() == "TRUE"

                    if is_key and col_name not in sheet_ctx.key_columns:
                        sheet_ctx.key_columns.append(col_name)

                    workbook_ctx.sheets[ws_name] = sheet_ctx

        return dfs, workbook_ctx
