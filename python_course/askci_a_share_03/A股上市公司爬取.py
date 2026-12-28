"""第三次作业：中国 A 股上市公司数据爬取"""

from pathlib import Path
from urllib.parse import urljoin

import pandas as pd
import requests
from bs4 import BeautifulSoup
from openpyxl.styles import Alignment

# 1. 按页抓取中商情报网 A 股列表，二维列表的第一行只存一次表头。
url = "https://s.askci.com/stock/a/0-0"
headers = {"User-Agent": "Mozilla/5.0"}
data = []

for page in range(1, 4):
    response = requests.get(url, params={"pageNum": page}, headers=headers, timeout=20)
    response.raise_for_status()
    soup = BeautifulSoup(response.content, "lxml")
    table = soup.find("table", id="myTable04")
    if table is None:
        raise ValueError(f"第 {page} 页未找到数据表格")

    columns = [th.get_text(strip=True) for th in table.select("thead th")]
    if page == 1:
        data.append(columns)
    elif columns != data[0]:
        raise ValueError(f"第 {page} 页表头与首页不一致")

    rows = table.select("tbody tr")
    if len(rows) != 20:
        raise ValueError(f"第 {page} 页记录数不是 20")
    for tr in rows:
        row = []
        for td in tr.find_all("td"):
            text = td.get_text(strip=True)
            # 招股书、公司财报若只显示图标，就保存对应的链接。
            link = td.find("a", href=True)
            if not text and link:
                text = urljoin(response.url, link["href"])
            row.append(text)
        if len(row) != len(columns):
            raise ValueError(f"第 {page} 页有数据行缺少或多出字段")
        data.append(row)

# 2. 将数据行和表头分别传给 DataFrame，检查序号是否连续。
df = pd.DataFrame(data[1:], columns=data[0])
print("原始数据维度：", df.shape)
print(df.head(5).to_string(index=False))
if df.shape != (60, 15) or df["序号"].tolist() != [str(i) for i in range(1, 61)]:
    raise ValueError("数据维度或序号异常，请检查分页结果")

# 3. 保存到脚本所在目录，不写入额外的行索引。
folder = Path(__file__).resolve().parent
csv_file = folder / "A股上市公司.csv"
excel_file = folder / "A股上市公司.xlsx"
df.to_csv(csv_file, index=False, encoding="utf-8-sig")
with pd.ExcelWriter(excel_file, engine="openpyxl") as writer:
    df.to_excel(writer, index=False, sheet_name="A股上市公司")
    sheet = writer.sheets["A股上市公司"]
    # 按字段设置列宽，产品类型和主营业务两列自动换行。
    widths = [8, 12, 17, 42, 9, 11, 25, 22, 12, 15, 10, 55, 25, 54, 54]
    for col, width in zip("ABCDEFGHIJKLMNO", widths):
        sheet.column_dimensions[col].width = width
    for cell in sheet["B"][1:]:
        cell.number_format = "000000"
    for row in sheet.iter_rows(min_row=2, min_col=14, max_col=15):
        for cell in row:
            cell.alignment = Alignment(wrap_text=True)

# 4. 按字符串读回，保留股票代码开头的零和金额的小数位。
csv_df = pd.read_csv(csv_file, encoding="utf-8-sig", dtype=str, keep_default_na=False)
excel_df = pd.read_excel(excel_file, dtype=str, keep_default_na=False)
for name, result in [("CSV", csv_df), ("Excel", excel_df)]:
    print(f"\n{name} 读回维度：", result.shape)
    print(result.head(3).to_string(index=False))
    if not result.equals(df):
        raise ValueError(f"{name} 读回数据与原始数据不一致")
print("验证通过，两个文件的表头和数据均与原始数据一致。")
