"""Audit published NYSE A/D revisions across immutable MBSS run artifacts.

This detects observed-count differences; it does not assume which vintage is
correct and never certifies Carson/NDR universe equivalence.
"""
from hashlib import sha256
from pathlib import Path
import json
import re

import numpy as np
import pandas as pd

MCCLELLAN_XLS='https://www.mcoscillator.com/data/osc_data/OSC-DATA.xls'


def audit_breadth_revision(previous_file, current, current_source, expected_last,
                           previous_run_id=None):
    """Compare *raw* prior-run observation values against this run's raw counts."""
    result={'status':'NOT_REQUESTED' if previous_file is None else 'PRIOR_RUN_UNAVAILABLE',
            'previous_run_id':previous_run_id if isinstance(previous_run_id,str) and
             re.fullmatch(r'\d+',previous_run_id) else None,
            'prior_observations_sha256':None,'same_day_pairs_compared':0,
            'overlap_dates':0,'revised_dates':[],
            'revisions':[],'affected_latest_10_sessions':False,
            'has_revisions':False,'eligible_for_signal':False,
            'safe_to_act':False,
            'warning':'Cross-run source revision is a provenance warning, never evidence of approved A/C signals.'}
    if previous_file is None:
        return result
    path=Path(previous_file)
    if not path.is_file():
        return result
    try:
        raw=path.read_bytes()
        result['prior_observations_sha256']=sha256(raw).hexdigest()
        old=pd.read_csv(path,dtype={'observation_date':'string','dataset':'string','field':'string','source':'string'})
        required={'observation_date','dataset','field','source','original_value'}
        if not required.issubset(old) or current_source!=MCCLELLAN_XLS:
            raise ValueError('prior schema or current provider is not approved McClellan XLS')
        old=old.loc[(old.dataset=='breadth')&old.field.isin(('advances','declines'))]
        if old.empty or old.source.isna().any() or not old.source.eq(MCCLELLAN_XLS).all():
            raise ValueError('prior observation issuer provenance unverified')
        if old[['observation_date','field']].duplicated().any():
            raise ValueError('duplicate prior observation dates or fields')
        if not old.observation_date.str.fullmatch(r'\d{4}-\d{2}-\d{2}').all():
            raise ValueError('noncanonical prior observation date')
        old['observation_date']=pd.to_datetime(old.observation_date,format='%Y-%m-%d',errors='raise')
        old['original_value']=pd.to_numeric(old.original_value,errors='coerce')
        old=old.pivot(index='observation_date',columns='field',values='original_value')
        if not {'advances','declines'}.issubset(old):
            raise ValueError('prior A/D fields incomplete')
        if not isinstance(current,pd.DataFrame) or not {'advances','declines'}.issubset(current):
            raise ValueError('current A/D fields unavailable')
        if current.index.has_duplicates or not current.index.is_monotonic_increasing:
            raise ValueError('current dates invalid')
        end=pd.Timestamp(expected_last)
        dates=old.index.intersection(current.index)
        dates=dates[dates<=end]
        result['overlap_dates']=len(dates)
        if dates.empty:
            result['status']='NO_SHARED_OBSERVATIONS'
            return result
        latest10=pd.DatetimeIndex(sorted(current.index[current.index<=end])[-10:])
        for date in dates:
            was=old.loc[date];now=current.loc[date]
            for field in ('advances','declines'):
                a=pd.to_numeric(was[field],errors='coerce')
                b=pd.to_numeric(now[field],errors='coerce')
                if (not pd.notna(a) or not pd.notna(b) or
                    not np.isfinite(a) or not np.isfinite(b) or
                    a<0 or b<0 or not float(a).is_integer() or not float(b).is_integer()):
                    raise ValueError('invalid A/D observation in historical comparison')
                result['same_day_pairs_compared']+=1
                if int(a)!=int(b):
                    result['revisions'].append({'date':str(date.date()),'field':field,
                                                'prior_value':int(a),'current_value':int(b),
                                                'delta_current_minus_prior':int(b-a)})
                    if date in latest10:result['affected_latest_10_sessions']=True
        result['revised_dates']=sorted(set(r['date'] for r in result['revisions']))
        result['has_revisions']=bool(result['revisions'])
        result['status']='REVISIONS_DETECTED' if result['has_revisions'] else 'NO_REVISIONS_IN_OVERLAP'
    except (ValueError,KeyError,TypeError,OSError,AttributeError) as exc:
        result['status']='PRIOR_OBSERVATIONS_INVALID'
        result['error']=type(exc).__name__+': '+str(exc)
        result['revisions']=[];result['revised_dates']=[]
        result['has_revisions']=False
        result['same_day_pairs_compared']=0
    return result
