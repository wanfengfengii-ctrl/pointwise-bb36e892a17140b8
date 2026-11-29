from tests.support import LeagueCase


class CourtTests(LeagueCase):
    def test_reject_outside_winner(self):
        _, (ab, cd) = self.semis()
        start = self.start(ab)
        response = self.court('/result', {'match': ab['match'], 'start_receipt': start['receipt'],
                                          'winner': 'C'}, status=409)
        self.assertEqual(response['error'], 'winner_outside_match')
        self.assertIsNone(self.court('/match', match=ab['match'])['result'])
        self.assertEqual(self.count('court', 'court_results'), 0)
        cd_result = self.result(self.start(cd), 'C')
        waiting = self.league('/final', {'receipts': [cd_result]}, status=202)
        self.assertEqual(waiting['missing'], [ab['match']])
        self.assertEqual(self.league('/final', status=404)['error'], 'final_not_found')

    def test_reject_result_before_start(self):
        _, (ab, _) = self.semis()
        body = {'match': ab['match'], 'start_receipt': 'missing-start', 'winner': 'A'}
        self.assertEqual(self.court('/result', body, status=409)['error'], 'match_not_started')
        start = self.start(ab)
        self.assertEqual(self.court('/result', body, status=409)['error'], 'start_receipt_conflict')
        self.assertIsNone(self.court('/match', match=ab['match'])['result'])
        self.assertEqual(self.result(start, 'A')['winner'], 'A')

    def test_result_replay_and_start_replay(self):
        _, (ab, cd) = self.semis()
        first = self.start(ab)
        result = self.result(first, 'A')
        self.site.stop('court')
        self.site.start_court()
        self.assertEqual(self.start(ab), first)
        self.assertEqual(self.result(first, 'A'), result)
        self.assertEqual(self.court('/result', match=ab['match']), result)
        changed = self.start_input(cd, request_id=first['request_id'])
        self.assertEqual(self.court('/start', changed, status=409)['error'], 'request_mismatch')
        duplicate = self.start_input(ab, request_id='next-request')
        self.assertEqual(self.court('/start', duplicate, status=409)['error'], 'already_started')
        changed_result = {'match': ab['match'], 'start_receipt': first['receipt'], 'winner': 'B'}
        self.assertEqual(self.court('/result', changed_result, status=409)['error'], 'result_conflict')
        self.assertEqual(self.count('court', 'court_starts'), 1)
        self.assertEqual(self.count('court', 'court_results'), 1)

    def test_reject_altered_ticket(self):
        _, (ab, _) = self.semis()
        body = dict(self.start_input(ab), players=['B', 'A'])
        self.assertEqual(self.court('/start', body, status=409)['error'], 'ticket_identity_conflict')
        self.assertIsNone(self.court('/match', match=ab['match'])['start'])
