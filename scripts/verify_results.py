"""独立读回最终表和 HTML，核对年度键、两张报告简表、来源案例与图像。"""
from pathlib import Path
from io import StringIO
import numpy as np
import pandas as pd
import nbformat
from bs4 import BeautifulSoup
from PIL import Image
from scripts.clean import NAMES, AMT

def verify(root):
    out=root/'outputs'
    df=pd.read_csv(out/'合格企业年度表.csv',encoding='utf-8-sig')
    assert not df.duplicated(['firm_id','report_year']).any()
    assert df.amount_unit.eq('万元').all()
    assert not df[['leverage_check','roe_check']].eq('超限').any().any()
    report=BeautifulSoup((root/'企业经营分析报告.html').read_text(encoding='utf8'),'html.parser')
    snapshots=pd.read_html(StringIO(str(report)))
    assert len(snapshots)==2
    rate,sample=snapshots
    r=rate.iloc[0]
    selected=df[(df.report_year==r.年度)&(df.industry==r.行业)&(df.revenue>0)].dropna(subset=['net_profit'])
    assert len(selected)==r.企业数
    assert np.isclose((selected.net_profit/selected.revenue).mean()*100,r.iloc[3],atol=.00501)
    assert np.isclose(selected.net_profit.sum()/selected.revenue.sum()*100,r.iloc[4],atol=.00501)
    for _,r in sample.iterrows():
        a=df[df.report_year.eq(r.上年)].set_index('firm_id').revenue.dropna()
        b=df[df.report_year.eq(r.本年)].set_index('firm_id').revenue.dropna()
        if r.样本=='平衡样本':
            overlap=a.index.intersection(b.index)
            a,b=a.loc[overlap],b.loc[overlap]
        assert [len(a),len(b)]==[r.上年企业数,r.本年企业数]
        assert np.allclose([a.mean(),b.mean(),b.mean()-a.mean()],r.iloc[-3:].astype(float),rtol=0,atol=.00501)
    for img in report.select('img'):
        with Image.open(root/img['src']) as im:
            assert im.width>600 and im.height>200 and im.convert('L').getextrema()[0]<100
    assert len(report.select('img'))==3
    check=df.dropna(subset=['assets','liabilities','equity'])
    assert (check.assets-check.liabilities-check.equity).abs().max()<=.03+1e-10
    ref=df.loc[df.report_id.eq('REP-E000953-2024-1')].iloc[0]
    assert np.isclose(ref.roe_ref,ref.net_profit/((ref.equity+ref.prior_ref_equity)/2))
    assert np.isclose(ref.roe_selected,ref.net_profit/((ref.equity+ref.prior_selected_equity)/2))
    cases=pd.read_csv(out/'原表抽查.csv',encoding='utf-8-sig')
    def value(s):
        s=str(s).replace(',','.')
        return -float(s[1:-1]) if s.startswith('(') else float(s)
    for _,row in cases.iterrows():
        filename=root/'data'/row.原文件
        if filename.suffix=='.csv':
            raw=pd.read_csv(filename,dtype=str,encoding='gb18030',sep=';',keep_default_na=False,skip_blank_lines=False)
            origin=raw.iloc[int(row.行号)-2]
        else:
            raw=pd.read_excel(filename,header=2,sheet_name='data',dtype=str,keep_default_na=False)
            origin=raw.iloc[int(row.行号)-4]
        factor={'元':.0001,'百万元':100,'万元':1}[origin.amount_unit]
        assert row.报告编号 in origin.to_list()
        assert np.allclose([value(origin.revenue)*factor,value(origin.net_profit)*factor],
                           [row.营业收入_万元,row.净利润_万元],atol=1e-8,rtol=0)
    notebook=nbformat.read(next(root.glob('*.ipynb')),4)
    cells=[c for c in notebook.cells if c.cell_type=='code']
    assert [c.execution_count for c in cells]==list(range(1,len(cells)+1))
    assert not any(o.output_type=='error' for c in cells for o in c.outputs)
    html_outputs=[o.data['text/html'] for c in cells for o in c.outputs if 'text/html' in o.get('data',{})]
    for name in ['报告简表一','报告简表二']:
        csv=pd.read_csv(out/(name+'.csv'))
        match=[pd.read_html(StringIO(h))[0] for h in html_outputs if all(col in h for col in csv.columns)]
        assert any(len(t)==len(csv) and t.iloc[:,-len(csv.columns):].columns.tolist()==csv.columns.tolist() and
                   all(np.allclose(t[c].astype(float),csv[c],atol=1e-5) if pd.api.types.is_numeric_dtype(csv[c])
                       else t[c].astype(str).equals(csv[c].astype(str)) for c in csv) for t in match)
    print(f'{len(cells)} 个代码单元顺序完整；{len(df)} 个唯一企业年度；两张简表、三图、双 ROE、原表两个来源案例均通过。')

if __name__=='__main__':
    verify(Path(__file__).resolve().parents[1])
