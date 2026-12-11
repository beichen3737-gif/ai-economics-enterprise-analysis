"""从 Notebook 的已核验汇总制作可离线打开的独立报告。"""
from pathlib import Path
from html import escape
import pandas as pd
from scripts.analysis import save

def prepare(dist,industry,adjacent,case):
    stats=dist[dist.年度.eq('合并')].set_index('指标')
    r,m=stats.loc['revenue'],stats.loc['margin']
    g=industry.loc[(industry.算术平均-industry.汇总比率).abs().idxmax()]
    years=adjacent.pivot(index='本年',columns='样本',values='均值变化')
    y=(years.全样本-years.平衡样本).abs().idxmax()
    selected=adjacent[adjacent.本年.eq(y)].copy()
    rate=pd.DataFrame({'年度':[g.report_year],'行业':[g.industry],'企业数':[g.企业数],
                       '算术平均利润率（%）':[100*g.算术平均],'汇总比率利润率（%）':[100*g.汇总比率]})
    rate=save(rate,'报告简表一')
    sample=save(selected.rename(columns={c:c+'（万元）' for c in ['上年均值','本年均值','均值变化']}),'报告简表二')
    e,b=case.iloc[0],case.iloc[1]
    early='2023-07-01' if e.report_year==2022 else '2024-07-01'
    a1=(f"六年合并的 {int(r.有效数):,} 条有效收入记录中，均值为 {r.均值:,.2f} 万元，中位数为 {r.中位数:,.2f} 万元，"
        f"最大值达 {r.最大值:,.2f} 万元。少数高收入报告拉长右尾，均值对这些报告较敏感。"
        f"利润率有 {int(m.有效数):,} 条有效记录，中位数为 {m.中位数:.2%}，中间一半介于 {m.Q1:.2%} 和 {m.Q3:.2%}，"
        f"最低值为 {m.最小值:.2%}。亏损可以产生负利润率；收入为零的企业年度无法进入这个分布。")
    a2=(f"{g.report_year} 年{g.industry}的 {g.企业数} 家企业使用相同有效样本。每家企业等权时，利润率为 {g.算术平均:.2%}；"
        f"以合计净利润除以合计收入，结果为 {g.汇总比率:.2%}，差 {(g.汇总比率-g.算术平均)*100:+.2f} 个百分点。"
        "第二种算法相当于按营业收入加权，收入规模大的企业对该结果的影响更大。")
    f,s=selected.iloc[0],selected.iloc[1]
    a3=(f"{int(y)-1} 至 {y} 年，全样本由 {f.上年企业数} 家变为 {f.本年企业数} 家，均值变化 {f.均值变化:+,.2f} 万元。"
        f"固定为连续两年都有收入的 {s.本年企业数} 家企业，均值变化为 {s.均值变化:+,.2f} 万元。"
        f"两种变化相差 {abs(f.均值变化-s.均值变化):,.2f} 万元。全样本还受企业进出报告样本影响；平衡样本描述持续可观察企业的变化。")
    a4=(f"{e.firm_id} 的 {int(e.report_year)} 年财报在 {early} 之前可见的版本为 {e.report_id}，收入 {e.revenue:,.4f} 万元。"
        f"到 2026-01-01 之前，可见 {b.published_date:%Y-%m-%d} 公布的 {b.report_id}，收入 {b.revenue:,.4f} 万元，"
        f"其替代字段指向 {b.supersedes_report_id}。早期只能依据当时的披露判断；后来的修订改变了研究者可观察的金额。"
        "核实修订原因还需要更正公告和账项明细。合成教学数据能说明版本和样本选择的影响，实际政策效果还需要现实样本、比较组与识别设计。")
    return rate,sample,[a1,a2,a3,a4]

def write_report(rate,sample,answers):
    def table(df):
        return '<div class="scroll">'+df.to_html(index=False,border=0,float_format=lambda v:f'{v:,.2f}')+'</div>'
    def figure(file,caption):
        return f'<figure><img src="outputs/{file}.png" alt="{caption}"><figcaption>{caption}</figcaption></figure>'
    sections=[('营业收入与利润率的分布',figure('营业收入分布','图 1 · 营业收入，万元')+figure('利润率分布','图 2 · 企业利润率，%')),
              ('同一批企业，两种利润率',table(rate)),('企业进出样本如何改变收入增幅',table(sample)+figure('收入变化','图 3 · 相邻年度平均收入变化，万元')),
              ('一份修订财报改变了什么','')]
    body=''.join(f'<section><h2>{h}</h2><p>{escape(t)}</p>{extra}</section>' for (h,extra),t in zip(sections,answers))
    css="""*{box-sizing:border-box}body{margin:0;background:white;color:#172a2d;font:16px/1.8 "Microsoft YaHei",sans-serif}
    main{max-width:930px;margin:auto;padding:45px 30px 72px}header{border-top:5px solid #176e7c;border-bottom:1px solid #aab9b9;padding:20px 0}
    header p,figcaption,footer{color:#516369;font-size:14px}h1{font-size:36px;line-height:1.27;margin:10px 0}h2{font-size:24px;margin:0 0 10px}
    section{padding:26px 0;border-bottom:1px solid #ccd4d4}figure{margin:16px 0}img{width:100%;height:auto}table{border-collapse:collapse;min-width:100%;font-variant-numeric:tabular-nums;font-size:14px}
    td,th{padding:8px;text-align:right;white-space:nowrap;border-bottom:1px solid #cdd8d9}th{background:#edf5f4;color:#174b50}.scroll{overflow-x:auto}footer{padding-top:20px}
    @media(max-width:600px){main{padding:20px 16px}h1{font-size:28px}h2{font-size:21px}}@media print{section,figure{break-inside:avoid}main{padding:0}}"""
    html=('<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
          '<title>企业经营分析 · 2019–2024</title><style>'+css+'</style><main><header><p>人工智能与经济学研究方法　/　企业经营分析</p>'
          '<h1>企业利润率与收入变化</h1><p>2019–2024 年合成教学数据　·　基准资料截止 2026 年 1 月 1 日（不含当天）</p></header>'+body+
          '<footer>来源：课程七份原表。两张简表与 Notebook 第 8 小题共用同一份统计结果。图表和数据均在本地。</footer></main></html>')
    Path('企业经营分析报告.html').write_text(html,encoding='utf8')
