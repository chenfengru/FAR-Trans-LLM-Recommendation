from collections import Counter
import unittest

from final.development.g1.audit import categories_asof,ratio,feature_rows,latest_rank,union_trace,agreement,compare_summary
from final.development.g0 import audit as g0
from hw2.ranking.scoring import rank_top10


class G1Tests(unittest.TestCase):
    def test_half_even(self):
        self.assertEqual(ratio(1,2_000_000),0)
        self.assertEqual(ratio(3,2_000_000),.000002)
        self.assertEqual(ratio(1,3),.333333)
        self.assertEqual(ratio(0,0),0)

    def test_categories_cutoff_conflict_missing_no_backfill(self):
        rows=[dict(ISIN='A',timestamp='2021-01-01',assetCategory='Stock'),
              dict(ISIN='A',timestamp='2021-02-01',assetCategory='Bond'),
              dict(ISIN='A',timestamp='2021-02-01',assetCategory='Stock'),
              dict(ISIN='B',timestamp='2021-01-01',assetCategory='Stock'),
              dict(ISIN='B',timestamp='2021-02-01',assetCategory='nan'),
              dict(ISIN='C',timestamp='2021-03-01',assetCategory='Stock')]
        actual=categories_asof(rows,'2021-03-01')
        self.assertIsNone(actual['A']);self.assertIsNone(actual['B']);self.assertNotIn('C',actual)

    def test_feature_rows_and_fixed_rule(self):
        ids=[f'A{i:02}' for i in range(50)]
        history={'A00':4,'A01':2,'UNKNOWN':2}
        categories={'A00':'stock','A01':'bond'}
        pop={asset:i+1 for i,asset in enumerate(ids)}
        rows=feature_rows(ids,history,categories,pop)
        self.assertEqual(rows[0]['prior_asset_buys'],4)
        self.assertEqual(rows[0]['category_affinity'],.5)
        self.assertEqual(rows[1]['category_affinity'],.25)
        self.assertEqual(rows[2]['category_affinity'],0)
        self.assertEqual(rows[0]['normalized_popularity'],.02)
        self.assertEqual(rank_top10(ids,rows)[0],'A00')
        self.assertEqual([r['candidate_id'] for r in rows],ids)

    def test_score_ties_use_pool_order(self):
        ids=[f'A{i:02}' for i in range(50)]
        rows=feature_rows(ids,{}, {},dict.fromkeys(ids,0))
        self.assertEqual(rank_top10(ids,rows),ids[:10])
        rev=list(reversed(ids));rows=feature_rows(rev,{}, {},dict.fromkeys(ids,0))
        self.assertEqual(rank_top10(rev,rows),rev[:10])

    def test_latest_pool_restriction_ties_and_fill_parity(self):
        pool=['A','B','C','D','E','F','G','H','I','J','K'];pop=dict.fromkeys(pool,1)
        last={'B':'2021-01-02','A':'2021-01-02','OUTSIDE':'2021-02-01'}
        actual=latest_rank(pool,last,pop)
        expected=g0.starter.recency_rankings({'invented':{'eligible_asset_ids':pool}},pop,
            {'invented':[(day,asset,'Buy') for asset,day in last.items()]})['invented']['latest_buy']
        self.assertEqual(actual,expected);self.assertEqual(actual[:2],['A','B'])
        self.assertNotIn('OUTSIDE',actual);self.assertEqual(len(set(actual)),10)

    def test_union_first_admission_trace(self):
        cbf=['A','B','C','D'];recent=['A','E','F','G'];repeat=['H','B','I','J'];history={'A':1,'H':2,'E':1}
        pool,sources=union_trace(cbf,recent,repeat,history,6)
        self.assertEqual(pool,g0.balanced_union([cbf,recent,repeat],6))
        self.assertEqual(sum(sources.values()),6)
        self.assertEqual(sources['repeat_history'],1)
        self.assertEqual(sources['recent_history'],1)
        self.assertEqual(sources['cbf'],3)
        self.assertEqual(sources['recent_popularity_fill'],1)

    def test_pool_pair_unchanged(self):
        pool=[f'A{i:02}' for i in range(50)];before=list(pool)
        pop=dict.fromkeys(pool,0)
        rank_top10(pool,feature_rows(pool,{}, {},pop));latest_rank(pool,{},pop)
        self.assertEqual(pool,before)

    def test_equal_score_not_equal_order(self):
        self.assertEqual(agreement(['A','B'],['B','A']),dict(exact_order=0,same_set=1))
        self.assertEqual(g0.starter.ndcg10(['A','B'],set()),g0.starter.ndcg10(['B','A'],set()))
        with self.assertRaises(ValueError):compare_summary({'x':.2},{'x':.3})
        compare_summary({50:2},{'50':2})


if __name__=='__main__':unittest.main()
