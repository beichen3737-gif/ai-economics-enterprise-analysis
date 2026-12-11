"""按披露时点构建面板。每个中间结果仅驻留内存，供 Notebook 分步展示。"""
from collections import Counter
from types import SimpleNamespace
import numpy as np
import pandas as pd
from scripts.clean import AMT, RATIO

KEY = ['firm_id','report_year']
OP = ['margin','leverage','per_employee','growth']
BASE = KEY + ['report_id'] + AMT + ['employees']
META = ['row','file']
TOL = 1e-8

def by_date(tables, blocks, cutoff):
    date = pd.Timestamp(cutoff)
    v = {k:d[d.published_date.lt(date)].copy() for k,d in tables.items()}
    audit = pd.DataFrame({k:[len(v[k]),d.published_date.isna().sum(),d.published_date.ge(date).sum()]
                          for k,d in tables.items()},index=['可见','日期未知','当天及以后']).T
    fin = pd.concat([v['f1'],v['f2']],ignore_index=True)
    ids = blocks.loc[blocks.published_date.lt(date),'report_id'].dropna()
    denied = fin.report_id.isin(ids)
    return v,audit,fin[~denied].reset_index(drop=True),int(denied.sum())

def match_codes(d, cross):
    d = d.reset_index(drop=True).copy()
    d['_idx'] = d.index
    cols = ['source_code','code_reference_date','_idx']
    m = d[cols].merge(cross.dropna(subset=['source_code','firm_id']),on='source_code')
    ok = m.valid_from.le(m.code_reference_date) & (m.valid_to_open | m.valid_to.gt(m.code_reference_date))
    hits = m[ok]
    count = hits.groupby('_idx').size().reindex(d.index,fill_value=0)
    unique = hits[hits._idx.isin(count[count.eq(1)].index)].set_index('_idx')
    d['firm_id'] = d.index.map(unique.firm_id)
    return d.drop(columns='_idx'), [int(count.eq(1).sum()),int(count.eq(0).sum()),int(count.gt(1).sum())]

def canonical(d, ident, money=False):
    nonempty = d.dropna(subset=[ident])
    cols = [c for c in nonempty if c not in META+[ident]]
    if money:
        cols = [c for c in cols if c not in AMT+['amount_unit']]
    grouped = nonempty.groupby(ident,sort=False)
    conflicts = grouped[cols].nunique(dropna=False).gt(1).any(axis=1)
    if money:
        n = grouped[AMT].count()
        partial = n.ne(0) & n.ne(grouped.size(),axis=0)
        conflicts |= partial.any(axis=1) | (grouped[AMT].max()-grouped[AMT].min()).gt(TOL).any(axis=1)
    bad = set(conflicts[conflicts].index)
    good = nonempty[~nonempty[ident].isin(bad)].drop_duplicates(ident)
    return good.copy(), bad

def select_reports(fin):
    hist,bad = canonical(fin,'report_id',True)
    flag = fin.report_id.isna() | fin.report_id.isin(bad)
    hold = set(fin.loc[flag,KEY].dropna().itertuples(index=False,name=None))
    keyed = hist.dropna(subset=KEY)
    refs = hist.set_index('report_id')
    audit = Counter({'缺号（来源行）':int(fin.report_id.isna().sum()),'同号冲突（来源行）':int(fin.report_id.isin(bad).sum()),
                     '同号冲突（编号）':len(bad),'等价副本去重（多余行）':len(fin)-int(flag.sum())-len(hist),
                     '缺号或同号冲突涉及（企业年度）':len(hold),'身份或年度未定（无冲突报告）':len(hist)-len(keyed)})
    dup = keyed.duplicated(KEY,keep=False)
    singles = keyed[~dup & keyed.supersedes_report_id.isna()]
    picked = [idx for idx,f,y in singles[KEY].itertuples() if (f,y) not in hold]
    for ky,g in keyed[dup | keyed.supersedes_report_id.notna()].groupby(KEY,sort=False):
        if ky in hold:
            continue
        reason = None
        links = dict(zip(g.report_id,g.supersedes_report_id))
        for rid,old in links.items():
            if pd.isna(old):
                continue
            if old == rid:
                reason='自引用'
            elif old in bad:
                reason='前档同号冲突'
            elif old in refs.index:
                prev = refs.loc[old]
                if (pd.notna(prev.report_year) and prev.report_year!=ky[1]) or (
                        pd.notna(prev.firm_id) and prev.firm_id!=ky[0]):
                    reason='前档企业或年度不符'
            if reason:
                break
        tails = set(links)-set(g.supersedes_report_id.dropna())
        if reason is None:
            if len(tails)!=1:
                reason='并列或循环'
            else:
                cur = next(iter(tails))
                visited=set()
                while pd.notna(cur) and cur in links and cur not in visited:
                    visited.add(cur)
                    cur=links[cur]
                if len(visited)!=len(links) or (pd.notna(cur) and (cur in visited or len(links)>1)):
                    reason='链不完整或循环'
        if reason:
            audit[reason+'暂缓（企业年度）']+=1
            continue
        if len(g)==1 and pd.notna(cur):
            audit['单候选且前档不可见或身份未定（企业年度）']+=1
        picked.append(g.index[g.report_id.eq(next(iter(tails)))][0])
    return hist,hist.loc[picked].sort_values(KEY).reset_index(drop=True),pd.Series(audit,name='数量')

def effective(d, ident):
    d = d.dropna(subset=['firm_id'])
    good,bad = canonical(d,ident)
    # 仅允许同一主体的明确修订淘汰旧记录；保留互不替代的活动记录供唯一性核查。
    owners = good.set_index(ident).firm_id
    old = good.supersedes_record_id
    conflict = old.isin(bad) | old.eq(good[ident]) | (old.isin(owners.index) & old.map(owners).ne(good.firm_id))
    usable = good[~conflict]
    retired = set(usable.supersedes_record_id.dropna())
    return usable[~usable[ident].isin(retired)].copy()

def lookup(left,right,on,cols,label,asof=False):
    left = left.reset_index(drop=True)
    keys = left[on].copy()
    keys['_idx'] = keys.index
    if asof:
        keys['asof'] = pd.to_datetime(left.report_year.astype(str)+'-12-31')
    candidates = keys.merge(right,on=on)
    if asof:
        ok = candidates.valid_from.le(candidates['asof'])
        candidates = candidates[ok & (candidates.valid_to_open | candidates.valid_to.gt(candidates['asof']))]
    count = candidates.groupby('_idx').size().reindex(left.index,fill_value=0)
    one = candidates[candidates._idx.isin(count[count.eq(1)].index)].set_index('_idx')
    out = left.join(one[cols]).copy()
    out[label+'_match'] = np.select([count.eq(1),count.gt(1)],['匹配','多条候选'],default='无有效记录')
    return out

def construct(tables,blocks,cutoff):
    v,audit,fin,nblock=by_date(tables,blocks,cutoff)
    cw = v['cross'].drop_duplicates(subset=[c for c in v['cross'] if c not in META])
    sources={'fin':fin,'reg':v['reg'],'attr':v['attr'],'key':v['key']}
    matched,counts={},{}
    for k,d in sources.items():
        matched[k],counts[k]=match_codes(d,cw)
    hist,selected,issues=select_reports(matched['fin'])
    reg=effective(matched['reg'],'registry_record_id')
    attr=effective(matched['attr'],'profile_record_id')
    key=effective(matched['key'],'list_record_id').rename(columns={'list_year':'report_year'})
    for label,frame in [('reg',reg),('attr',attr),('key',key)]:
        frame.rename(columns={c:label+'_'+c for c in ['version','published_date']},inplace=True)
    ind,badind=canonical(v['ind'],'report_id')
    ind=ind.rename(columns={'published_date':'ind_published_date'})
    regcols=['registry_record_id','firm_name','established_date','exit_date','exit_date_open','reg_version','reg_published_date']
    r=lookup(selected,reg,['firm_id'],regcols,'reg')
    a=lookup(r,attr,['firm_id'],['profile_record_id','industry','district','enterprise_type','attr_version','attr_published_date'],'attr',True)
    k=lookup(a,key,KEY,['list_record_id','is_key','rating','key_version','key_published_date'],'key')
    k['is_key']=k.is_key.where(k.is_key.isin(['是','否']),'未知')
    panel=lookup(k,ind,['report_id'],RATIO+['ind_published_date','roe_prior_report_id'],'ind')
    panel.loc[panel.report_id.isin(badind),'ind_match']='同号冲突'
    assert not panel.duplicated(KEY).any()
    pd.testing.assert_frame_equal(panel[BASE],selected[BASE])
    return SimpleNamespace(cutoff=cutoff,vis=audit,fin=fin,nblock=nblock,matched=matched,
        counts=pd.DataFrame(counts,index=['唯一匹配','零匹配','多匹配']).T,
        issues=issues,hist=hist,selected=selected,reg=reg,r=r,a=a,k=k,panel=panel)

def calculate(p):
    x=p.panel.copy()
    prior=x[KEY+['report_id','equity','revenue']].rename(columns={'report_id':'prior_selected_id','equity':'prior_selected_equity','revenue':'prior_revenue'})
    prior['report_year']+=1
    x=x.merge(prior,on=KEY,how='left',validate='one_to_one')
    x['margin']=x.net_profit.div(x.revenue.where(x.revenue.gt(0)))
    x['leverage']=x.liabilities.div(x.assets.where(x.assets.gt(0)))
    x['per_employee']=x.revenue.div(x.employees.astype(float).where(x.employees.gt(0)))
    x['growth']=x.revenue.div(x.prior_revenue.where(x.prior_revenue.gt(0)))-1
    x['leverage_check']=np.select([(x.leverage-x.asset_liability_ratio).abs().gt(TOL),
                                 x.leverage.notna() & x.asset_liability_ratio.notna()],['超限','一致'],default='无法核对')
    ref=p.hist.set_index('report_id')
    ids=x.roe_prior_report_id
    prior_eq=ids.map(ref.equity)
    x['prior_ref_equity']=prior_eq
    avg=(x.equity+prior_eq)/2
    statuses=[
        (ids.isna(),'指标未引用前档'),(~ids.isin(ref.index),'前档不可见或不合格'),
        (ids.map(ref.firm_id).ne(x.firm_id) | ids.map(ref.report_year).ne(x.report_year-1).fillna(True),'身份或年度不符'),
        (x.published_date.gt(x.ind_published_date) | ids.map(ref.published_date).gt(x.ind_published_date),'报告晚于指标'),
        (avg.isna() | x.net_profit.isna(),'财报字段缺失'),(avg.le(0),'平均权益非正'),
        (x.roe.isna(),'原表ROE缺失')]
    x['roe_check']=np.select([m.fillna(True).astype(bool) for m,_ in statuses],[s for _,s in statuses],default='一致')
    x['roe_ref']=(x.net_profit/avg.where(avg.gt(0))).where(x.roe_check.eq('一致'))
    x.loc[(x.roe_ref-x.roe).abs().gt(TOL),'roe_check']='超限'
    avg2=(x.equity+x.prior_selected_equity)/2
    x['roe_selected']=x.net_profit/avg2.where(avg2.gt(0))
    x['roe_difference']=x.roe_selected-x.roe_ref
    p.checked=x
    p.final=x[~(x.leverage_check.eq('超限')|x.roe_check.eq('超限'))].copy()
    p.final.rename(columns={'amount_unit':'source_amount_unit'},inplace=True)
    p.final['amount_unit']='万元'
    return p
