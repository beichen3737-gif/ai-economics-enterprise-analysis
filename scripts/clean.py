"""四步读取并清洗课程原表；clean 返回诊断、前档拦截证据及业务表。"""
from pathlib import Path
import re
import unicodedata
import numpy as np
import pandas as pd
from IPython.display import display

AMT = ['revenue', 'net_profit', 'assets', 'liabilities', 'equity']
RATIO = ['asset_liability_ratio', 'roe', 'current_ratio', 'quick_ratio']
NAMES = dict(reg='enterprise_registry.csv', attr='enterprise_profile_history.xlsx',
             f1='financial_batch_1.csv', f2='financial_batch_2.xlsx', cross='entity_crosswalk.csv',
             key='key_enterprise_history.xlsx', ind='financial_indicators.csv')
IDS = dict(reg='registry_record_id', attr='profile_record_id', f1='report_id', f2='report_id',
           cross='source_code', key='list_record_id', ind='report_id')
MISSING = {'', 'NA', 'N/A', 'null', '--'}

def norm(v):
    return unicodedata.normalize('NFKC', str(v)).replace('\ufeff', '').replace('\u200b', '').strip()

def dates(s):
    out = pd.to_datetime(s.where(s.str.fullmatch(r'\d{4}[-/]\d{1,2}[-/]\d{1,2}', na=False))
                         .str.replace('/', '-', regex=False), format='%Y-%m-%d', errors='coerce')
    ser = s.str.fullmatch(r'\d{1,5}(?:\.0+)?', na=False)
    out.loc[ser] = pd.to_datetime(pd.to_numeric(s[ser]), unit='D', origin='1899-12-30', errors='coerce')
    return out

def numbers(s):
    t = s.str.replace(r'^\(([\d.,]+)\)$', r'-\1', regex=True)
    return pd.to_numeric(t.where(t.str.fullmatch(r'[+-]?(?:\d+(?:[.,]\d+)?|[.,]\d+)', na=False))
                         .str.replace(',', '.', regex=False), errors='coerce').astype(float)

def clean(kind, folder=Path('data'), verbose=True):
    path = folder / NAMES[kind]
    excel = path.suffix == '.xlsx'
    if excel:
        raw = pd.read_excel(path, sheet_name='data', header=2, dtype=str, keep_default_na=False, engine='openpyxl')
    else:
        cross = kind == 'cross'
        raw = pd.read_csv(path, sep=',' if cross else ';', encoding='utf-8' if cross else 'gb18030',
                          dtype=str, keep_default_na=False, skip_blank_lines=False)
    raw.index += 4 if excel else 2
    raw.index.name = '原始行号'
    if verbose:
        print(path.name, '原始行列', raw.shape)
        display(raw.head(10))
    raw.columns = [norm(k).removeprefix('来源_') for k in raw.columns]
    assert raw.columns.is_unique
    t = raw.apply(lambda s: s.map(norm)).replace(list(MISSING), np.nan)
    fields = [c for c in t if c != 'export_batch_note' and not c.startswith('Unnamed:')]
    hdr = t[IDS[kind]].eq(IDS[kind])
    total = t.eq('合计').any(axis=1)
    blank = t[fields].isna().all(axis=1) & ~total
    counts = {'重复表头':int(hdr.sum()), '汇总行':int(total.sum()), '全空业务行':int(blank.sum())}
    s = t.loc[~(hdr | total | blank), fields].copy()
    d = s.copy()
    d['file'] = path.name
    d['row'] = d.index
    invalid = pd.Series('', index=d.index)
    def flag(c, mask, label):
        mask = mask.fillna(False)
        counts[label] = int(mask.sum())
        invalid.loc[mask] += c + '=' + s.loc[mask,c].fillna('∅').astype(str) + '|'
    for c in fields:
        if c.endswith('_date') or c in ('valid_from','valid_to'):
            if c in ('valid_to','exit_date'):
                d[c+'_open'] = s[c].isna()
            d[c] = dates(s[c].astype('string'))
            flag(c, s[c].notna() & d[c].isna(), c+' 日期未知')
        elif c in ('report_year','list_year','version','employees'):
            n = numbers(s[c].astype('string'))
            good = n.mod(1).eq(0) & n.ge(0)
            d[c] = n.where(good).astype('Int64')
            flag(c, s[c].notna() & ~good, c+' 非法整数')
    if kind == 'reg':
        bad = d.published_date.lt(d.established_date)
        flag('published_date',bad,'公布早于成立')
        d.loc[bad,'published_date'] = pd.NaT
    block = pd.DataFrame(columns=['report_id','published_date'])
    if kind in ('f1','f2'):
        unit = s.amount_unit.map({'元':.0001, '万元':1., '百万元':100.})
        flag('amount_unit',unit.isna(),'单位缺失或未知')
        for c in AMT:
            n = numbers(s[c].astype('string'))
            flag(c,s[c].notna() & n.isna(), c+' 无法解析')
            if c in ('revenue','assets','liabilities'):
                flag(c,n.lt(0),c+' 负值')
                n = n.where(n.ge(0))
            d[c] = n*unit
            # 核对时保留未知单位下的原金额，避免将两个不同原值误作相等。
            invalid.loc[unit.isna()] += c+'='+s.loc[unit.isna(),c].fillna('∅')+'|'
        counts.update({'剔除前亏损':int(d.net_profit.lt(0).sum()),'剔除前负权益':int(d.equity.lt(0).sum())})
        imbalance = (d.assets-d.liabilities-d.equity).abs().gt(.03)
        counts['会计恒等式超限'] = int(imbalance.sum())
        block = d.loc[imbalance,['report_id','published_date']].copy()
        d = d.loc[~imbalance].copy()
        if verbose:
            i = d.revenue.idxmax()
            print('最高收入回查',path.name,i,s.at[i,'revenue'],s.at[i,'amount_unit'],'→',d.at[i,'revenue'],'万元')
    if kind == 'ind':
        for c in RATIO:
            txt = s[c].astype('string')
            pc = txt.str.endswith('%',na=False)
            v = numbers(txt.str.replace(r'%$','',regex=True))
            factor = s.ratio_unit.map({'decimal':1.,'percent':.01,'%':.01}).where(~pc,.01)
            d[c] = v*factor
            flag(c,txt.notna() & d[c].isna(),c+' 无法换算')
        assert s.total_asset_turnover.isna().all()
    d['invalid_raw'] = invalid.reindex(d.index)
    business = [c for c in d if c not in ('file','row')]
    diag = pd.DataFrame(index=raw.columns)
    diag['原类型'] = raw.dtypes.astype(str)
    diag['原空单元'] = raw.eq('').sum()
    diag['规范缺失(含标记)'] = t.isna().sum()
    diag['业务表类型'] = d.dtypes.astype(str)
    diag['业务表空值'] = d.isna().sum()
    if verbose:
        display(diag.fillna('已删除'))
        print('额外的完整重复行',d.duplicated(business).sum())
        for c in [IDS[kind],'source_code','firm_id','report_year','list_year']:
            if c in d:
                print(c,'缺失', d[c].isna().sum(),'非空键中的额外重复行',d[c].dropna().duplicated().sum())
        for ref in ['supersedes_record_id','supersedes_report_id','roe_prior_report_id']:
            if ref in d:
                used = d[ref].dropna()
                print(ref,'非空',len(used),'自引',d[ref].eq(d[IDS[kind]]).sum(),
                      '本表主键集中未见',(~used.isin(d[IDS[kind]])).sum(),'（跨批或跨表引用在后续核对）')
        if kind=='key':
            for c in ['is_key','rating']:
                display(d[c].fillna('〈空〉').value_counts().to_frame('行数'))
        display(pd.Series(counts,name='来源行数').to_frame())
        print('清洗后业务行',len(d))
        display(d.head(10))
    return d.reset_index(drop=True), block, raw
