import pandas as pd
import numpy as np
from openpyxl import load_workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
import sys, os
data_path = "../data/modified_emissions0413.xlsx"
df = pd.read_excel(data_path, index_col=0,sheet_name='Sheet1')

od_cols = [c for c in df.columns]   # 10个OD列

# 城市编号列表（从行名推断）
cities = sorted(set(int(idx.split("-")[0]) for idx in df.index))
methods = ["modified_capacity", "modified_density",
           "modified_degree", "modified_speed"]

# 下降% = (original - modified) / original * 100
records = []
for city in cities:
    orig_key = f"{city}-original"
    orig_row = df.loc[orig_key]
    for method in methods:
        mod_key = f"{city}-{method}"
        mod_row = df.loc[mod_key]
        pct_drops = (orig_row - mod_row) / orig_row * 100   # 正值=下降
        row = {"城市": city, "改造方式": method}
        for col, val in zip(od_cols, pct_drops):
            row[col] = val
        row["平均下降%"] = pct_drops.mean()
        records.append(row)

result_df = pd.DataFrame(records)

output_file = "../output/carbon_reduction_analysis.xlsx"
with pd.ExcelWriter(output_file, engine="openpyxl") as writer:
    # Sheet1: 原始数据
    df.to_excel(writer, sheet_name="原始数据")

    # Sheet2: 逐OD下降百分比
    result_df.to_excel(writer, sheet_name="各OD下降百分比", index=False)

    # Sheet3: 汇总 — 每城市×每方式的平均下降%（透视表）
    pivot = result_df.pivot(index="城市", columns="改造方式", values="平均下降%")
    pivot.columns.name = None
    pivot.reset_index(inplace=True)
    pivot.to_excel(writer, sheet_name="平均下降汇总", index=False)

wb = load_workbook(output_file)

def style_sheet(ws, header_color="4472C4"):
    header_fill = PatternFill("solid", start_color=header_color, end_color=header_color)
    header_font = Font(bold=True, color="FFFFFF", name="Arial", size=10)
    center = Alignment(horizontal="center", vertical="center")
    thin = Side(style="thin", color="BFBFBF")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = center
        cell.border = border

    alt_fill = PatternFill("solid", start_color="EAF0FB", end_color="EAF0FB")
    for i, row in enumerate(ws.iter_rows(min_row=2), start=2):
        for cell in row:
            cell.font = Font(name="Arial", size=10)
            cell.alignment = center
            cell.border = border
            if i % 2 == 0:
                cell.fill = alt_fill
            # 数字格式
            if isinstance(cell.value, float):
                cell.number_format = "0.00%"  # 百分比列

    for col in ws.columns:
        max_len = max((len(str(c.value)) if c.value else 0 for c in col), default=8)
        ws.column_dimensions[get_column_letter(col[0].column)].width = min(max_len + 4, 30)

    ws.freeze_panes = "A2"

# 各OD下降百分比 sheet — 数字是百分比值（如3.5 表示3.5%），用数值格式
ws2 = wb["各OD下降百分比"]
style_sheet(ws2, "4472C4")
for row in ws2.iter_rows(min_row=2):
    for cell in row:
        if isinstance(cell.value, float):
            cell.number_format = "0.0000"   # 百分比数值保留4位小数

# 平均下降汇总 sheet
ws3 = wb["平均下降汇总"]
style_sheet(ws3, "70AD47")
for row in ws3.iter_rows(min_row=2):
    for cell in row:
        if isinstance(cell.value, float):
            cell.number_format = "0.0000"

# 原始数据 sheet 简单美化
ws1 = wb["原始数据"]
style_sheet(ws1, "ED7D31")
for row in ws1.iter_rows(min_row=2):
    for cell in row:
        if isinstance(cell.value, float):
            cell.number_format = "0.000000"

wb.save(output_file)
print(f"✅ 已生成：{output_file}")
print(f"   包含工作表：原始数据 / 各OD下降百分比 / 平均下降汇总")