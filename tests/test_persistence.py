from tests.support import LeagueCase, OPENING, REPLACEMENT, SWAP


class PersistenceTests(LeagueCase):
    def test_reinitialization_keeps_roster_edits_and_deletions(self):
        snapshot = self.league('/seed', {'order': OPENING})
        edited = self.league('/roster/entrant', {'entrant': 'A', 'name': '林安（修订）',
                                                   'eligible': False})
        other = self.league('/roster/entrant', {'entrant': 'C', 'name': '陈澄（修订）'})
        self.league('/roster/remove', {'entrant': 'D'})
        self.site.restart()
        self.assertFalse(self.league('/roster/initialize', {})['initialized'])
        self.assertEqual(self.league('/roster/entrant', entrant='A'), edited)
        self.assertEqual(self.league('/roster/entrant', entrant='C'), other)
        self.assertEqual(self.league('/roster/entrant', entrant='D', status=404)['error'],
                         'entrant_not_found')
        self.assertEqual(self.league('/seed', {'order': OPENING}, status=400)['error'], 'invalid_seeds')
        self.league('/roster/entrant', {'entrant': 'A', 'eligible': True})
        self.assertEqual(self.league('/seed', {'order': OPENING}, status=400)['error'], 'invalid_seeds')
        self.assertEqual(self.league('/seeds')['snapshots'], [snapshot])

    def test_replaced_ticket_cannot_start_after_reopen(self):
        _, (ab, cd) = self.semis()
        confirmed = self.correct(REPLACEMENT)
        self.site.restart()
        self.assertEqual(self.correct(REPLACEMENT), confirmed)
        self.assertEqual(self.correct(SWAP, status=409)['error'], 'request_mismatch')
        for old in (ab, cd):
            self.assertEqual(self.league('/ticket', {'match': old['match']}, status=404)['error'],
                             'official_match_not_found')
        self.site.stop('league')
        for old in (ab, cd):
            self.assertEqual(self.court('/start', self.start_input(old), status=409)['error'],
                             'ticket_retired')
            self.assertIsNone(self.court('/match', match=old['match'])['start'])
        self.assertEqual(self.count('court', 'court_starts'), 0)

    def test_committed_court_decision_survives_lost_response(self):
        original, (ab, _) = self.semis()
        self.site.discard_next('/internal/replacements')
        pending = self.correct(REPLACEMENT, status=202)
        self.assertEqual(pending['state'], 'pending')
        self.assertEqual(self.league('/draw'), original)
        self.assertEqual(self.court('/start', self.start_input(ab), status=409)['error'],
                         'ticket_retired')
        self.site.restart()
        self.assertEqual(self.league('/correction', number='correction-1'), pending)
        self.assertEqual(self.league('/draw'), original)
        self.assertEqual(self.correct(SWAP, status=409)['error'], 'request_mismatch')
        confirmed = self.correct(REPLACEMENT)
        self.assertEqual(confirmed['state'], 'confirmed')
        self.assertEqual(confirmed['draw'], self.league('/draw'))
        self.assertEqual(self.correct(REPLACEMENT), confirmed)
        self.assertIsNone(self.court('/match', match=ab['match'])['start'])
        self.assertEqual(self.count('court', 'court_starts'), 0)
