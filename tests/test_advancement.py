from tests.support import LeagueCase, SWAP


class AdvancementTests(LeagueCase):
    def test_repeated_receipt_waits_for_other_match(self):
        _, (ab, cd) = self.semis()
        self.correct(SWAP)
        ab_result = self.result(self.start(ab), 'A')
        body = {'receipts': [ab_result, ab_result]}
        self.assertEqual(self.league('/final', body, status=202),
                         {'state': 'waiting', 'missing': [cd['match']]})
        self.assertEqual(self.league('/final', {'receipts': []}, status=202)['missing'], [cd['match']])
        self.assertEqual(self.league('/final', status=404)['error'], 'final_not_found')
        self.assertEqual(self.league('/ticket', {'match': 'final-1'}, status=404)['error'],
                         'official_match_not_found')
        cd_result = self.result(self.start(cd), 'C')
        final = self.league('/final', {'receipts': [cd_result]})
        self.assertEqual(final['players'], ['C', 'A'])
        self.assertEqual([item['receipt'] for item in final['origins']],
                         [cd_result['receipt'], ab_result['receipt']])

    def test_reject_forged_or_cross_match_receipts_atomically(self):
        _, (ab, cd) = self.semis()
        ab_result = self.result(self.start(ab), 'A')
        cd_result = self.result(self.start(cd), 'C')
        fabricated = [dict(cd_result, match=ab['match']), dict(cd_result, receipt=ab_result['receipt']),
                      dict(cd_result, winner='D')]
        for impostor in fabricated:
            with self.subTest(impostor=impostor):
                error = self.league('/final', {'receipts': [ab_result, impostor]}, status=409)
                self.assertEqual(error['error'], 'result_identity_conflict')
        self.assertEqual(self.league('/final', {'receipts': []}, status=202)['missing'],
                         [ab['match'], cd['match']])
        self.assertEqual(self.league('/final', {'receipts': [ab_result, cd_result]})['players'],
                         ['A', 'C'])

    def test_already_accepted_result_follows_pair_to_new_slot(self):
        _, (ab, cd) = self.semis()
        ab_result = self.result(self.start(ab), 'A')
        self.league('/final', {'receipts': [ab_result]}, status=202)
        self.correct(SWAP)
        cd_result = self.result(self.start(cd), 'C')
        final = self.league('/final', {'receipts': [cd_result]})
        self.assertEqual(final['players'], ['C', 'A'])
        self.assertEqual(final['origins'][1], {'slot': 'right', 'winner': 'A', 'match': ab['match'],
                                               'receipt': ab_result['receipt']})
        self.assertEqual(self.correct(SWAP)['draw']['revision'], final['revision'])
        self.assertEqual(self.correct(SWAP, number='new', status=409)['error'], 'semifinals_closed')
