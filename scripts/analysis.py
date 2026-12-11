from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scripts.clean import AMT,RATIO
from scripts.panel import KEY,OP
from IPython.display import display

OUT=Path('outputs')
LABEL={'margin':'利润率','leverage':'资产负债率','per_employee':'人均营业收入','revenue':'营业收入'}
def save(df,name):
    OUT.mkdir(exist_ok=True)
    df.to_csv(OUT/(name+'.csv'),index=False,encoding='utf-8-sig')
    return df

def coverage(p):
    reg=p.reg[~p.reg.firm_id.duplicated(keep=False)]
    unknown=reg.established_date.isna() | (reg.exit_date.isna() & ~reg.exit_date_open)
    rows=[]
    for y in range(2019,2025):
        period=(reg.established_date.le(f'{y}-12-31') & (reg.exit_date_open | reg.exit_date.ge(f'{y}-01-01')))
        active=set(reg.loc[~unknown & period,'firm_id'])
        found=set(p.matched['fin'].query('report_year==@y').firm_id.dropna())
        qualified=set(p.final.query('report_year==@y').firm_id)
        groups=[len(active & qualified),len((active & found)-qualified),len(active-found)]
        assert sum(groups)==len(active)
        rows.append([y,len(active),*groups,int(unknown.sum())])
    return save(pd.DataFrame(rows,columns=['年度','可确认存续','入选','有财报未入选','未发现财报','存续日期未知企业']), '登记企业报告覆盖')

def missing_info(x):
    d=x.assign(行业=x.industry.fillna('未知'),年度=x.report_year)
    for k in ['reg','attr','key','ind']:
        d[k+'未匹配']=d[k+'_match'].ne('匹配').astype(int)
    for k in ['firm_name','established_date','exit_date']+AMT+['employees','district','enterprise_type']+RATIO:
        d[k+'空数']=d[k].isna().astype(int)
    d['重点未知数']=d.is_key.eq('未知').astype(int)
    cols=[c for c in d if c.endswith(('未匹配','空数','未知数'))]
    return save(d.groupby(['年度','行业'])[cols].sum().reset_index(),'分年分行业缺失')

def distribution(x):
    allrows=[]
    for y,s in [*x.groupby('report_year'),('合并',x)]:
        for c in ['revenue','margin']:
            v=s[c].dropna()
            allrows.append([str(y),c,len(v),v.mean(),v.median(),v.std(ddof=1),v.quantile(.25),
                            v.quantile(.75),v.min(),v.max()])
    return save(pd.DataFrame(allrows,columns=['年度','指标','有效数','均值','中位数','样本标准差','Q1','Q3','最小值','最大值']),'年度与合并分布')

def charts(x,diff=None):
    plt.rcParams.update({'font.sans-serif':['Microsoft YaHei','SimHei','Noto Sans CJK SC','DejaVu Sans'],
                         'axes.unicode_minus':False,'axes.spines.top':False,'axes.spines.right':False,
                         'figure.dpi':110})
    if diff is not None:
        fig,ax=plt.subplots(figsize=(8.8,3.5),layout='constrained')
        for c,m,color in [('全样本','o','#176e7c'),('平衡样本','s','#b55928')]:
            v=diff[diff.样本.eq(c)]
            ax.plot(v.本年,v.均值变化,marker=m,label=c,color=color,lw=2)
        ax.axhline(0,color='#777777',lw=.8)
        ax.set(xlabel='本年（与相邻上年比较）',ylabel='平均收入变化（万元）',title='相邻年度平均营业收入变化')
        ax.set_xticks(v.本年)
        ax.legend(frameon=False)
        fig.savefig(OUT/'收入变化.png',dpi=145)
        return fig
    figs=[]
    for c in ['revenue','margin']:
        vals=x[c].dropna()*(100 if c=='margin' else 1)
        unit='%' if c=='margin' else '万元'
        fig,axs=plt.subplots(1,2,figsize=(10,3.4),layout='constrained',width_ratios=[2,1])
        axs[0].hist(vals,bins=60,color='#176e7c')
        axs[0].set(xlabel=LABEL[c]+f'（{unit}）',ylabel='企业年度数（对数刻度）',yscale='log',title='直方图')
        axs[1].boxplot(vals,vert=True,patch_artist=True,boxprops={'facecolor':'#bfdfe1'},
                       flierprops={'markersize':3,'alpha':.45})
        axs[1].set(ylabel=LABEL[c]+f'（{unit}）',title='箱形图',xticks=[1],xticklabels=['六年合并'])
        fig.suptitle(f'{LABEL[c]}分布 · {len(vals):,} 个有效企业年度')
        fig.savefig(OUT/(LABEL[c]+'分布.png'),dpi=145)
        figs.append(fig)
    return figs

def original_cases(x,raw):
    cases=pd.concat([x[x.net_profit.lt(0)].nsmallest(1,'net_profit'),x.nlargest(1,'revenue')]).copy()
    rows=[]
    for role,(_,r) in zip(['亏损','最高收入'],cases.iterrows()):
        origin=raw[r.file].loc[r.row]
        rows.append([role,r.file,r.row,r.report_id,origin.revenue,origin.net_profit,origin.amount_unit,
                     r.revenue,r.net_profit,r.assets-r.liabilities-r.equity])
    return save(pd.DataFrame(rows,columns=['案例','原文件','行号','报告编号','原收入','原净利润','原单位',
                '营业收入_万元','净利润_万元','恒等式差_万元']),'原表抽查')

def margins(x):
    s=x.dropna(subset=['industry','margin'])
    s=s[s.industry.ne('未知')]
    g=s.groupby(['report_year','industry'])
    out=g.agg(企业数=('firm_id','size'),算术平均=('margin','mean'),净利润合计=('net_profit','sum'),收入合计=('revenue','sum'))
    out['汇总比率']=out.净利润合计/out.收入合计
    return save(out.reset_index(),'行业利润率')

def adjacent(x):
    rows=[]
    for y in range(2020,2025):
        a=x[x.report_year.eq(y-1)].set_index('firm_id').revenue.dropna()
        b=x[x.report_year.eq(y)].set_index('firm_id').revenue.dropna()
        common=a.index.intersection(b.index)
        for label,l,r in [('全样本',a,b),('平衡样本',a.loc[common],b.loc[common])]:
            rows.append([y-1,y,label,len(l),len(r),l.mean(),r.mean(),r.mean()-l.mean()])
    return save(pd.DataFrame(rows,columns=['上年','本年','样本','上年企业数','本年企业数','上年均值','本年均值','均值变化']),'相邻年度收入')

def key_groups(x):
    unknown=x.industry.fillna('未知').eq('未知') | x.is_key.eq('未知')
    u=save(unknown.groupby(x.report_year).sum().rename('行业或身份未知').reset_index(),'分组排除数')
    s=x[~unknown]
    complete=AMT+['employees','industry','district','enterprise_type']
    cols=['revenue','margin','leverage','per_employee']
    keys=['report_year','industry','is_key']
    groups=s[keys].drop_duplicates().sort_values(keys).set_index(keys).index
    parts=[]
    for label,d in [('逐项有效',s),('信息完整',s.dropna(subset=complete))]:
        g=d.groupby(keys)[cols].agg(['count','mean']).reindex(groups)
        for c in cols:
            g[c,'count']=g[c,'count'].fillna(0).astype(int)
        g.columns=[LABEL[c]+('有效数' if a=='count' else '均值') for c,a in g]
        parts.append(g.reset_index().assign(样本=label))
    return u,save(pd.concat(parts,ignore_index=True),'重点与非重点分组')

def replay_compare(early,base,year):
    def year_frame(p):
        return p.final[p.final.report_year.eq(year)].set_index(KEY)
    a,b=year_frame(early),year_frame(base)
    union=a[['report_id']].join(b[['report_id']],how='outer',lsuffix='_早期',rsuffix='_基准').reset_index()
    union['范围']=np.select([union.report_id_早期.isna(),union.report_id_基准.isna()],['仅基准','仅早期'],default='共同')
    common=a.index.intersection(b.index)
    return union,a.loc[common],b.loc[common]

def differences(a,b,cols):
    rows=[]
    for c in cols:
        l,r=a[c],b[c]
        comparable=l.notna() & r.notna()
        if pd.api.types.is_numeric_dtype(l):
            same=pd.Series(np.isclose(l.astype(float),r.astype(float),atol=1e-12,rtol=1e-12,equal_nan=True),index=l.index)
        else:
            same=l.eq(r).fillna(False)
        bothna=l.isna() & r.isna()
        rows.append([c,len(l),int((comparable & same).sum()),int(bothna.sum()),
                     int((l.isna() & r.notna()).sum()),int((l.notna() & r.isna()).sum()),int((comparable & ~same).sum())])
    return pd.DataFrame(rows,columns=['字段','共同企业数','均有值且相同','均缺失','早缺基准有','早有基准缺','均有值且改变'])

def side(a,b,idx,cols):
    return pd.concat([a.loc[[idx],cols].assign(时点='早期'),b.loc[[idx],cols].assign(时点='基准')]).reset_index()
