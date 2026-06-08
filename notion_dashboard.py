#!/usr/bin/env python3
"""
记账数据大屏生成器
从 Notion 拉取记账数据 → 生成 HTML 可视化大屏
用法: python3 notion_dashboard.py [--output PATH]
"""
import json, urllib.request, sys, os, datetime

# --- Config ---
def get_api_key():
    env_path = os.path.expanduser("~/.hermes/.env")
    with open(env_path) as f:
        for line in f:
            if line.startswith("NOTION_API_KEY="):
                return line.strip().split("=", 1)[1]
    raise RuntimeError("NOTION_API_KEY not found in ~/.hermes/.env")

API_KEY = get_api_key()
DB_ID = "20f485d3-432e-4155-bcf6-2e534def3f78"
HEADERS = {
    "Authorization": f"Bearer {API_KEY}",
    "Notion-Version": "2022-06-28",
    "Content-Type": "application/json"
}

# --- Fetch Data ---
def fetch_all_entries():
    all_results = []
    has_more = True
    start_cursor = None
    while has_more:
        body = {"page_size": 100}
        if start_cursor:
            body["start_cursor"] = start_cursor
        req = urllib.request.Request(
            f"https://api.notion.com/v1/databases/{DB_ID}/query",
            data=json.dumps(body).encode(),
            headers=HEADERS,
            method="POST"
        )
        with urllib.request.urlopen(req) as resp:
            data = json.loads(resp.read().decode())
            all_results.extend(data.get("results", []))
            has_more = data.get("has_more", False)
            start_cursor = data.get("next_cursor")
    return all_results

def parse_entry(r):
    props = r.get("properties", {})
    name = ""
    for t in props.get("Name", {}).get("title", []):
        name += t.get("plain_text", "")
    amount = props.get("金额", {}).get("number") or 0
    cat1_obj = props.get("一级分类", {}).get("select")
    cat1 = cat1_obj.get("name", "") if cat1_obj else ""
    cat2_obj = props.get("二级分类", {}).get("select")
    cat2 = cat2_obj.get("name", "") if cat2_obj else ""
    type_obj = props.get("类型", {}).get("select")
    etype = type_obj.get("name", "支出") if type_obj else "支出"
    date_obj = props.get("日期", {}).get("date")
    date_str = date_obj.get("start", "") if date_obj else ""
    merchant = ""
    for t in props.get("商户", {}).get("rich_text", []):
        merchant += t.get("plain_text", "")
    pay_obj = props.get("支付方式", {}).get("select")
    payment = pay_obj.get("name", "") if pay_obj else ""
    note = ""
    for t in props.get("备注", {}).get("rich_text", []):
        note += t.get("plain_text", "")
    confirmed = props.get("已确认", {}).get("checkbox", False)
    return {
        "name": name, "amount": amount, "cat1": cat1, "cat2": cat2,
        "type": etype, "date": date_str, "merchant": merchant,
        "payment": payment, "note": note, "confirmed": confirmed
    }

# --- Analytics ---
def analyze(entries):
    now = datetime.date.today()
    this_month = f"{now.year}-{now.month:02d}"
    
    # Filter this month's expenses
    monthly_expenses = [e for e in entries if e["date"].startswith(this_month) and e["type"] == "支出"]
    monthly_income = [e for e in entries if e["date"].startswith(this_month) and e["type"] == "收入"]
    
    total_expense = sum(e["amount"] for e in monthly_expenses)
    total_income = sum(e["amount"] for e in monthly_income)
    
    # Category breakdown
    cat_expense = {}
    for e in monthly_expenses:
        cat_expense[e["cat1"]] = cat_expense.get(e["cat1"], 0) + e["amount"]
    
    # Daily trend
    daily = {}
    for e in monthly_expenses:
        day = e["date"][-2:] if e["date"] else "?"
        daily[day] = daily.get(day, 0) + e["amount"]
    
    # Payment method breakdown
    payment_breakdown = {}
    for e in monthly_expenses:
        p = e["payment"] or "未记录"
        payment_breakdown[p] = payment_breakdown.get(p, 0) + e["amount"]
    
    # Sub-category top 10
    subcat = {}
    for e in monthly_expenses:
        key = f"{e['cat1']}/{e['cat2']}" if e['cat2'] else e['cat1']
        subcat[key] = subcat.get(key, 0) + e["amount"]
    top_subcat = sorted(subcat.items(), key=lambda x: -x[1])[:10]
    
    # Recent entries
    recent = sorted(entries, key=lambda x: x["date"], reverse=True)[:20]
    
    # Daily avg
    days_in_month = now.day
    daily_avg = round(total_expense / max(days_in_month, 1), 1)
    
    # Weekday pattern
    weekday_total = [0]*7
    weekday_count = [0]*7
    for e in monthly_expenses:
        try:
            d = datetime.date.fromisoformat(e["date"])
            weekday_total[d.weekday()] += e["amount"]
            weekday_count[d.weekday()] += 1
        except:
            pass
    
    return {
        "total_expense": total_expense,
        "total_income": total_income,
        "balance": total_income - total_expense,
        "cat_expense": cat_expense,
        "daily": daily,
        "payment_breakdown": payment_breakdown,
        "top_subcat": top_subcat,
        "recent": recent,
        "daily_avg": daily_avg,
        "weekday_total": weekday_total,
        "weekday_count": weekday_count,
        "month_label": f"{now.year}年{now.month}月",
        "entry_count": len(entries),
        "monthly_expense_count": len(monthly_expenses),
    }

# --- Color palette ---
CAT_COLORS = {
    "餐饮": "#FF6B35", "交通": "#4ECDC4", "购物": "#FF69B4",
    "居住": "#A0522D", "数码": "#95A5A6", "娱乐": "#9B59B6",
    "教育": "#2ECC71", "医疗": "#E74C3C", "服饰": "#F1C40F",
    "人情社交": "#E91E63", "收入": "#00BCD4", "其他": "#607D8B"
}
PAYMENT_COLORS = {
    "微信": "#07C160", "支付宝": "#1677FF", "现金": "#95A5A6",
    "银行卡": "#A0522D", "信用卡": "#9B59B6", "花呗": "#1677FF",
    "京东白条": "#E74C3C", "其他": "#607D8B", "未记录": "#BDC3C7"
}
WEEKDAY_NAMES = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]

# --- Generate HTML ---
def generate_html(stats, entries):
    cat_labels = json.dumps(list(stats["cat_expense"].keys()))
    cat_values = json.dumps(list(stats["cat_expense"].values()))
    cat_colors = json.dumps([CAT_COLORS.get(c, "#607D8B") for c in stats["cat_expense"].keys()])
    
    daily_labels = json.dumps(sorted(stats["daily"].keys()))
    daily_values = json.dumps([stats["daily"].get(d, 0) for d in sorted(stats["daily"].keys())])
    
    pay_labels = json.dumps(list(stats["payment_breakdown"].keys()))
    pay_values = json.dumps(list(stats["payment_breakdown"].values()))
    pay_colors = json.dumps([PAYMENT_COLORS.get(p, "#607D8B") for p in stats["payment_breakdown"].keys()])
    
    wk_labels = json.dumps(WEEKDAY_NAMES)
    wk_values = json.dumps(stats["weekday_total"])
    
    # Top subcat bar data
    sub_labels = json.dumps([s[0] for s in stats["top_subcat"]])
    sub_values = json.dumps([s[1] for s in stats["top_subcat"]])
    
    # Recent entries table rows
    recent_rows = ""
    for e in stats["recent"]:
        color = CAT_COLORS.get(e["cat1"], "#607D8B")
        sign = "+" if e["type"] == "收入" else "-"
        recent_rows += f"""
        <tr>
          <td>{e['date'] or '-'}</td>
          <td>{e['name'] or '-'}</td>
          <td style="color:{'#2ECC71' if e['type']=='收入' else '#E74C3C'}">{sign}¥{e['amount']}</td>
          <td><span class="cat-tag" style="background:{color}">{e['cat1'] or '-'}</span></td>
          <td>{e['payment'] or '-'}</td>
          <td>{'✅' if e['confirmed'] else '⏳'}</td>
        </tr>"""
    
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>💰 智能记账大屏</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.7/dist/chart.umd.min.js"></script>
<style>
  * {{ margin:0; padding:0; box-sizing:border-box; }}
  body {{
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'PingFang SC', sans-serif;
    background: #0f0f1a;
    color: #e0e0e0;
    min-height: 100vh;
    padding: 24px;
  }}
  .header {{
    text-align: center;
    padding: 20px 0 16px;
    border-bottom: 1px solid rgba(255,255,255,0.06);
    margin-bottom: 24px;
  }}
  .header h1 {{
    font-size: 28px;
    font-weight: 700;
    background: linear-gradient(135deg, #667eea, #764ba2, #f093fb);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    letter-spacing: 2px;
  }}
  .header .sub {{ color: #888; font-size: 13px; margin-top: 6px; }}
  .header .update-time {{ color: #555; font-size: 11px; margin-top: 4px; }}
  
  /* KPI Cards */
  .kpi-row {{
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 16px;
    margin-bottom: 24px;
  }}
  .kpi-card {{
    background: rgba(255,255,255,0.04);
    border: 1px solid rgba(255,255,255,0.06);
    border-radius: 16px;
    padding: 20px;
    text-align: center;
    backdrop-filter: blur(10px);
  }}
  .kpi-card .label {{ font-size: 12px; color: #888; text-transform: uppercase; letter-spacing: 1px; }}
  .kpi-card .value {{
    font-size: 32px;
    font-weight: 700;
    margin: 8px 0;
    font-variant-numeric: tabular-nums;
  }}
  .kpi-card .value.expense {{ color: #ff6b6b; }}
  .kpi-card .value.income {{ color: #51cf66; }}
  .kpi-card .value.balance {{ color: #74c0fc; }}
  .kpi-card .value.avg {{ color: #ffd43b; }}
  .kpi-card .sub {{ font-size: 11px; color: #666; }}
  
  /* Chart Grid */
  .chart-grid {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 16px;
    margin-bottom: 24px;
  }}
  .chart-card {{
    background: rgba(255,255,255,0.04);
    border: 1px solid rgba(255,255,255,0.06);
    border-radius: 16px;
    padding: 20px;
  }}
  .chart-card h3 {{
    font-size: 14px;
    font-weight: 600;
    color: #bbb;
    margin-bottom: 16px;
    display: flex;
    align-items: center;
    gap: 8px;
  }}
  .chart-card h3 .icon {{ font-size: 16px; }}
  .chart-container {{ position: relative; width: 100%; }}
  
  /* Full width chart */
  .chart-full {{
    grid-column: 1 / -1;
  }}
  
  /* Table */
  .table-card {{
    background: rgba(255,255,255,0.04);
    border: 1px solid rgba(255,255,255,0.06);
    border-radius: 16px;
    padding: 20px;
    margin-bottom: 24px;
  }}
  .table-card h3 {{
    font-size: 14px;
    font-weight: 600;
    color: #bbb;
    margin-bottom: 12px;
  }}
  table {{
    width: 100%;
    border-collapse: collapse;
    font-size: 13px;
  }}
  th {{
    text-align: left;
    padding: 8px 12px;
    color: #666;
    font-weight: 500;
    font-size: 11px;
    text-transform: uppercase;
    letter-spacing: 0.5px;
    border-bottom: 1px solid rgba(255,255,255,0.06);
  }}
  td {{
    padding: 10px 12px;
    border-bottom: 1px solid rgba(255,255,255,0.03);
  }}
  tr:hover {{ background: rgba(255,255,255,0.02); }}
  .cat-tag {{
    display: inline-block;
    padding: 2px 10px;
    border-radius: 10px;
    font-size: 11px;
    color: white;
    font-weight: 500;
  }}
  
  /* Responsive */
  @media (max-width: 768px) {{
    .kpi-row {{ grid-template-columns: repeat(2, 1fr); }}
    .chart-grid {{ grid-template-columns: 1fr; }}
  }}
  
  /* Footer */
  .footer {{
    text-align: center;
    padding: 20px;
    color: #444;
    font-size: 11px;
  }}
</style>
</head>
<body>

<div class="header">
  <h1>💰 智能记账数据大屏</h1>
  <div class="sub">{stats['month_label']} · 共 {stats['entry_count']} 条记录 · 本月 {stats['monthly_expense_count']} 笔支出</div>
  <div class="update-time">数据更新于 {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')}</div>
</div>

<!-- KPI -->
<div class="kpi-row">
  <div class="kpi-card">
    <div class="label">本月支出</div>
    <div class="value expense">¥{stats['total_expense']:,.1f}</div>
    <div class="sub">日均 ¥{stats['daily_avg']}</div>
  </div>
  <div class="kpi-card">
    <div class="label">本月收入</div>
    <div class="value income">¥{stats['total_income']:,.1f}</div>
  </div>
  <div class="kpi-card">
    <div class="label">本月结余</div>
    <div class="value balance">¥{stats['balance']:,.1f}</div>
  </div>
  <div class="kpi-card">
    <div class="label">日均消费</div>
    <div class="value avg">¥{stats['daily_avg']}</div>
    <div class="sub">按 {datetime.date.today().day} 天计算</div>
  </div>
</div>

<!-- Charts Row 1 -->
<div class="chart-grid">
  <div class="chart-card">
    <h3><span class="icon">🍩</span> 支出分类占比</h3>
    <div class="chart-container" style="height:280px">
      <canvas id="catChart"></canvas>
    </div>
  </div>
  <div class="chart-card">
    <h3><span class="icon">📊</span> 二级分类 TOP 10</h3>
    <div class="chart-container" style="height:280px">
      <canvas id="subcatChart"></canvas>
    </div>
  </div>
</div>

<!-- Charts Row 2 -->
<div class="chart-grid">
  <div class="chart-card chart-full">
    <h3><span class="icon">📈</span> 每日消费趋势</h3>
    <div class="chart-container" style="height:220px">
      <canvas id="dailyChart"></canvas>
    </div>
  </div>
</div>

<!-- Charts Row 3 -->
<div class="chart-grid">
  <div class="chart-card">
    <h3><span class="icon">💳</span> 支付方式分布</h3>
    <div class="chart-container" style="height:240px">
      <canvas id="payChart"></canvas>
    </div>
  </div>
  <div class="chart-card">
    <h3><span class="icon">📅</span> 星期消费规律</h3>
    <div class="chart-container" style="height:240px">
      <canvas id="weekChart"></canvas>
    </div>
  </div>
</div>

<!-- Recent Table -->
<div class="table-card">
  <h3>📋 最近记录</h3>
  <table>
    <thead>
      <tr><th>日期</th><th>描述</th><th>金额</th><th>分类</th><th>支付</th><th>状态</th></tr>
    </thead>
    <tbody>
      {recent_rows}
    </tbody>
  </table>
</div>

<div class="footer">
  Powered by Hermes AI · 数据来自 Notion 记账本 · 每日自动刷新
</div>

<script>
const defaultFont = {{ family: '-apple-system, sans-serif', size: 11 }};
Chart.defaults.color = '#888';
Chart.defaults.font = defaultFont;

// Category Doughnut
new Chart(document.getElementById('catChart'), {{
  type: 'doughnut',
  data: {{
    labels: {cat_labels},
    datasets: [{{ data: {cat_values}, backgroundColor: {cat_colors}, borderWidth: 0, hoverOffset: 8 }}]
  }},
  options: {{
    responsive: true,
    maintainAspectRatio: false,
    cutout: '60%',
    plugins: {{
      legend: {{ position: 'right', labels: {{ padding: 12, usePointStyle: true, pointStyle: 'circle' }} }}
    }}
  }}
}});

// Sub-category Top 10 Horizontal Bar
new Chart(document.getElementById('subcatChart'), {{
  type: 'bar',
  data: {{
    labels: {sub_labels},
    datasets: [{{ data: {sub_values}, backgroundColor: 'rgba(102,126,234,0.6)', borderColor: 'rgba(102,126,234,1)', borderWidth: 1, borderRadius: 4 }}]
  }},
  options: {{
    responsive: true,
    maintainAspectRatio: false,
    indexAxis: 'y',
    plugins: {{ legend: {{ display: false }} }},
    scales: {{
      x: {{ grid: {{ color: 'rgba(255,255,255,0.04)' }} }},
      y: {{ grid: {{ display: false }} }}
    }}
  }}
}});

// Daily Trend
new Chart(document.getElementById('dailyChart'), {{
  type: 'line',
  data: {{
    labels: {daily_labels},
    datasets: [{{
      data: {daily_values},
      borderColor: '#667eea',
      backgroundColor: 'rgba(102,126,234,0.1)',
      fill: true,
      tension: 0.4,
      pointRadius: 3,
      pointBackgroundColor: '#667eea'
    }}]
  }},
  options: {{
    responsive: true,
    maintainAspectRatio: false,
    plugins: {{ legend: {{ display: false }} }},
    scales: {{
      y: {{ grid: {{ color: 'rgba(255,255,255,0.04)' }} }},
      x: {{ grid: {{ display: false }} }}
    }}
  }}
}});

// Payment Doughnut
new Chart(document.getElementById('payChart'), {{
  type: 'doughnut',
  data: {{
    labels: {pay_labels},
    datasets: [{{ data: {pay_values}, backgroundColor: {pay_colors}, borderWidth: 0, hoverOffset: 6 }}]
  }},
  options: {{
    responsive: true,
    maintainAspectRatio: false,
    cutout: '55%',
    plugins: {{
      legend: {{ position: 'bottom', labels: {{ padding: 10, usePointStyle: true, pointStyle: 'circle' }} }}
    }}
  }}
}});

// Weekday Pattern
new Chart(document.getElementById('weekChart'), {{
  type: 'bar',
  data: {{
    labels: {wk_labels},
    datasets: [{{
      data: {wk_values},
      backgroundColor: ['rgba(102,126,234,0.5)','rgba(102,126,234,0.5)','rgba(102,126,234,0.5)',
                         'rgba(102,126,234,0.5)','rgba(102,126,234,0.5)',
                         'rgba(240,147,251,0.5)','rgba(240,147,251,0.5)'],
      borderRadius: 6
    }}]
  }},
  options: {{
    responsive: true,
    maintainAspectRatio: false,
    plugins: {{ legend: {{ display: false }} }},
    scales: {{
      y: {{ grid: {{ color: 'rgba(255,255,255,0.04)' }} }},
      x: {{ grid: {{ display: false }} }}
    }}
  }}
}});
</script>
</body>
</html>"""

# --- Main ---
if __name__ == "__main__":
    output_path = os.path.expanduser("~/.hermes/scripts/dashboard.html")
    if "--output" in sys.argv:
        idx = sys.argv.index("--output")
        if idx + 1 < len(sys.argv):
            output_path = sys.argv[idx + 1]
    
    print("正在从 Notion 拉取记账数据...")
    raw = fetch_all_entries()
    entries = [parse_entry(r) for r in raw]
    print(f"共获取 {len(entries)} 条记录")
    
    stats = analyze(entries)
    print(f"本月支出: ¥{stats['total_expense']:.1f} | 收入: ¥{stats['total_income']:.1f}")
    
    html = generate_html(stats, entries)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"\n✅ 大屏已生成: {output_path}")
    print(f"   用浏览器打开即可查看")
