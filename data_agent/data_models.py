
from dataclasses import dataclass, field
from typing import Dict, List

@dataclass
class ColumnContext:
    name: str
    description: str = ""

@dataclass
class SheetContext:
    sheet_name: str
    description: str = ""
    columns: Dict[str, ColumnContext] = field(default_factory=dict)
    key_columns: List[str] = field(default_factory=list)

@dataclass
class WorkbookContext:
    workbook_name: str
    description: str = ""
    sheets: Dict[str, SheetContext] = field(default_factory=dict)
