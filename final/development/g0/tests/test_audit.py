import math
from pathlib import Path
import tempfile
import unittest

from final.development.g0.audit import (
    Totals, balanced_union, candidates_for, end_day, oracle_ndcg,
    prepare_transactions, read_historical, snapshot, validate_schedule,
)
from third_party.teacher_far_trans import starter


def event(uid='invented', asset='A00', day='2021-01-01', kind='Buy', tid='1'):
    return dict(customerID=uid,ISIN=asset,timestamp=day,transactionType=kind,transactionID=tid)


class G0Tests(unittest.TestCase):
    def test_schedule(self):
        validate_schedule()
        self.assertEqual([end_day(c) for c in ('2021-03-01','2021-05-01','2021-07-01')],
                         ['2021-04-30','2021-06-30','2021-08-30'])

    def test_duplicates_initial_positions_and_repeats(self):
        buy=event()
        rows,excluded=prepare_transactions([buy,dict(buy),event(tid='-1'),event(tid='2')])
        self.assertEqual(len(rows),2)
        self.assertEqual(excluded,dict(exact_duplicate_rows=1,reconstructed_initial_position_rows=1))

    def test_global_date_gate_before_identity_and_types(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'transactions.csv'
            p.write_text('timestamp,transactionID,customerID,ISIN,transactionType\n'
                         '2021-08-29,1,invented,A00,Buy\n'
                         '2021-09-01,NOT_AN_INT,DO_NOT_USE,DO_NOT_USE,INVALID\n')
            rows,metadata=read_historical(p)
            clean,_=prepare_transactions(rows)
            self.assertEqual(len(clean),1)
            self.assertEqual(metadata['max_retained_day'],'2021-08-29')

    def test_full_universe_oracle_and_empty_truth(self):
        truth={f'A{i:02}' for i in range(12)}
        pool=list(sorted(truth))[:5]
        expected=sum(1/math.log2(i+2) for i in range(5))/sum(1/math.log2(i+2) for i in range(10))
        self.assertAlmostEqual(oracle_ndcg(pool,truth),expected)
        self.assertLess(oracle_ndcg(pool,truth),1)
        self.assertEqual(oracle_ndcg(pool,set()),0)
        self.assertAlmostEqual(oracle_ndcg(list(truth),truth),1)
        self.assertAlmostEqual(starter.ndcg10(pool,truth),expected)

    def test_macro_micro_and_coverage(self):
        totals=Totals()
        totals.add(['A','B'],['A','B'],{'A','C'})
        totals.add(['A','B'],['B','A'],set())
        r=totals.summary()
        self.assertEqual(r['candidate_recall_all'],.25)
        self.assertEqual(r['candidate_recall_nonempty'],.5)
        self.assertEqual(r['candidate_recall_micro'],.5)
        self.assertEqual(r['ranking_coverage'],0)
        self.assertEqual(r['nonempty_truth_users'],1)
        with self.assertRaises(ValueError):totals.add(['A','A'],['A'],set())

    def test_deterministic_union_budget_and_order(self):
        self.assertEqual(balanced_union([['A','B','C'],['A','D','E'],['F','B','G']],5),['A','F','B','D','C'])
        self.assertEqual(balanced_union([['A'],['A']],50),['A'])

    def test_recency_frequency_common_cbf_and_cold_fill(self):
        features={f'A{i:02}':['x'] for i in range(60)}
        pop={k:i for i,k in enumerate(features)}
        history={'A00':3,'A01':1};last={'A00':'2021-01-01','A01':'2021-02-01'}
        pools,cbf,latest,cold=candidates_for(history,last,features,pop)
        self.assertEqual(pools['recent_buy50'][:2],['A01','A00'])
        self.assertEqual(pools['repeat_buy50'][:2],['A00','A01'])
        self.assertEqual(latest[:2],['A01','A00'])
        self.assertFalse(cold)
        self.assertTrue(all(len(v)==len(set(v))==50 for v in pools.values()))
        self.assertEqual(pools['cbf50'],starter.order(starter.content_scores(history,features))[:50])
        _,cold_order,_,cold=candidates_for({}, {},features,pop)
        self.assertTrue(cold)
        self.assertEqual(cold_order,starter.order(pop))

    def test_latest_buy_matches_unmodified_starter(self):
        features={f'A{i:02}':['x'] for i in range(60)}
        pop={k:i for i,k in enumerate(features)}
        counts={'A00':3,'A01':1,'A02':1}
        last={'A00':'2021-01-01','A01':'2021-02-01','A02':'2021-02-01'}
        _,_,actual,_=candidates_for(counts,last,features,pop)
        events={'invented':[(day,asset,'Buy') for asset,day in last.items()] + [('2021-02-28','A03','Sell')]}
        expected=starter.recency_rankings({'invented':{'eligible_asset_ids':list(features)}},pop,events)
        self.assertEqual(actual,expected['invented']['latest_buy'])

    def test_asof_universe_warmth_and_target_boundaries(self):
        assets=[dict(ISIN=f'A{i:02}',timestamp='2020-01-01') for i in range(50)]
        assets.append(dict(ISIN='LATE',timestamp='2021-04-01'))
        profiles=[dict(customerID='warm',timestamp='2000-01-01'),dict(customerID='future',timestamp='2021-03-02')]
        data={'asset_information.csv':assets,'customer_information.csv':profiles,
              'close_prices.csv':[dict(ISIN=f'A{i:02}',timestamp='2021-02-28',closePrice='1') for i in range(49)] +
                  [dict(ISIN='A49',timestamp='2021-02-28',closePrice='0'),dict(ISIN='A49',timestamp='2021-02-27',closePrice='1')],
              'transactions.csv':[event('warm',day='2021-02-28'),event('warm',day='2021-03-01',tid='2'),
                  event('warm',day='2021-04-29',tid='3'),event('warm','A01','2021-04-30',tid='4'),
                  event('future',day='2021-02-28',tid='5')]}
        snap=snapshot(data,'2021-03-01')
        self.assertEqual(len(snap['assets']),50)
        self.assertEqual(snap['users'],['warm'])
        self.assertEqual(snap['history']['warm']['A00'],1)
        self.assertEqual(snap['truth']['warm'],{'A00'})
        self.assertNotIn('LATE',snap['assets'])
        self.assertEqual(snap['last_buy']['warm']['A00'],'2021-02-28')


if __name__=='__main__':unittest.main()
