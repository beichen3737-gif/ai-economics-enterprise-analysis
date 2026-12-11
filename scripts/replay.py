"""历史回放的分组比较与可追溯例证。"""
import pandas as pd
from scripts.analysis import save,side,differences,replay_compare
from scripts.panel import OP,calculate,construct
from scripts.clean import RATIO

DATES={2022:'2023-07-01',2023:'2024-07-01'}

def history(tables,blocks,base):
    early={y:calculate(construct(tables,blocks,c)) for y,c in DATES.items()}
    pairs={y:replay_compare(p,base,y) for y,p in early.items()}
    return early,pairs

def scope(pairs):
    union=pd.concat([u for u,_,_ in pairs.values()],ignore_index=True)
    n=union.groupby(['report_year','范围']).size().unstack(fill_value=0).reset_index()
    return save(n,'回放样本范围'),save(union[union.范围.ne('共同')],'回放单侧企业')

def compare(pairs,cols,name):
    return save(pd.concat([differences(a,b,cols).assign(年度=y) for y,(_,a,b) in pairs.items()],
                           ignore_index=True),name)

def versions(pairs,base):
    counts=[]
    cases=[]
    refs=base.hist.set_index('report_id').supersedes_report_id.to_dict()
    def linked(new,old):
        seen=set()
        while pd.notna(new) and new in refs and new not in seen:
            seen.add(new)
            new=refs[new]
            if pd.notna(new) and new==old:
                return True
        return False
    for y,(_,a,b) in pairs.items():
        changed=a.report_id.ne(b.report_id)
        linked_ids=[i for i in a.index[changed] if linked(b.at[i,'report_id'],a.at[i,'report_id'])]
        counts.append([y,changed.sum(),len(linked_ids)])
        if linked_ids:
            changes=(b.loc[linked_ids,'revenue']-a.loc[linked_ids,'revenue']).abs().dropna()
            chosen=changes.idxmax() if not changes.empty else linked_ids[0]
            cases.append(side(a,b,chosen,['report_id','supersedes_report_id','published_date','revenue']))
    return save(pd.DataFrame(counts,columns=['年度','报告号变化','有明确替代链']),'回放修订计数'),save(pd.concat(cases),'回放财报修订案例')

def disclosures(pairs):
    counts=[]
    cases=[]
    for y,(_,a,b) in pairs.items():
        mask=(a.report_id.eq(b.report_id) & a.ind_match.ne('匹配') & b.ind_match.eq('匹配') &
              b.ind_published_date.ge(DATES[y]))
        counts.append([y,mask.sum()])
        if mask.any():
            cases.append(side(a,b,a.index[mask][0],['report_id','ind_match','ind_published_date']+RATIO))
    return save(pd.DataFrame(counts,columns=['年度','报告不变且指标晚披露']),'回放晚披露计数'),save(pd.concat(cases),'回放指标案例')

def attributes(pairs):
    counts=[]
    cases=[]
    for y,(_,a,b) in pairs.items():
        for col,identifier,prefix in [('industry','profile_record_id','attr'),('is_key','list_record_id','key')]:
            l,r=a[col].replace('未知',None),b[col].replace('未知',None)
            # 不同种类的未知都并入“未知”；两边均未知不计作变化。
            new=l.isna() & r.notna()
            lost=l.notna() & r.isna()
            changed=l.notna() & r.notna() & l.ne(r)
            counts.append([y,col,len(a),new.sum(),lost.sum(),changed.sum()])
            candidates=a.index[changed | new | lost]
            if len(candidates):
                cases.append(side(a,b,candidates[0],[col,identifier,prefix+'_version',prefix+'_published_date',prefix+'_match']).assign(核查属性=col))
    return save(pd.DataFrame(counts,columns=['年度','属性','共同企业','未知到已知','已知到未知','已知取值改变']),'回放属性变化'),save(pd.concat(cases),'回放属性案例')

def roe_case(pairs,exclude):
    cols=['report_id','net_profit','equity','roe_prior_report_id','prior_ref_equity','roe_ref','roe_check',
          'prior_selected_id','prior_selected_equity','roe_selected']
    options=[]
    for y,(_,a,b) in pairs.items():
        changed=a.prior_selected_id.fillna('').ne(b.prior_selected_id.fillna('')) | a.roe_prior_report_id.fillna('').ne(b.roe_prior_report_id.fillna(''))
        one_na=a.roe_ref.isna() & (b.roe_ref.notna() | b.roe_selected.notna())
        for mask in [changed & one_na,changed,one_na]:
            ids=[i for i in a.index[mask] if i[0] not in exclude]
            if ids:
                options.append(side(a,b,ids[0],cols))
                break
    out=options[0].copy()
    out['重算二说明']=['上年无入选报告' if pd.isna(r.prior_selected_id) else '权益或利润缺失' if pd.isna(r.prior_selected_equity) or pd.isna(r.equity) or pd.isna(r.net_profit) else '平均权益非正' if r.equity+r.prior_selected_equity<=0 else '可计算' for r in out.itertuples()]
    return save(out,'回放ROE案例')
