from tests.support import LeagueCase, OPENING, emit_scenario


class DrawTests(LeagueCase):
    def test_issue_semifinals(self):
        draw, tickets = self.semis()
        self.assertEqual(draw['order'], OPENING)
        self.assertEqual(draw['revision'], 1)
        self.assertEqual(self.league('/draw'), draw)
        claims = draw['claims']
        expected = [['left', ['A', 'B']], ['right', ['C', 'D']]]
        actual = [[claim['slot'], claim['players']] for claim in claims]
        self.assertEqual(actual, expected)
        self.assertEqual(len({claim['match'] for claim in claims}), 2)
        for claim, ticket in zip(claims, tickets):
            self.assertEqual(ticket['match'], claim['match'])
            self.assertEqual(ticket['players'], claim['players'])
            self.assertEqual(ticket['meet'], self.meet)
            self.assertEqual(ticket, self.court('/ticket', match=claim['match']))
            self.assertEqual(ticket, self.ticket(claim['match']))
        downstream_expected = {'players': [['A', 'B'], ['C', 'D']], 'same_match_ids': True}
        downstream_actual = {'players': [ticket['players'] for ticket in tickets],
                             'same_match_ids': [ticket['match'] for ticket in tickets]
                             == [claim['match'] for claim in claims]}
        self.assertEqual(downstream_actual, downstream_expected)
        emit_scenario('v1', {'order': OPENING}, expected, actual, downstream_expected,
                      downstream_actual, ['app/draw/pairing.py', 'app/draw/publication.py',
                                          'app/court/tickets.py'],
                      '手取第 1 与第 4、第 2 与第 3，逐场比较签表与台端原单')

    def test_snapshot_keeps_submitted_order(self):
        snapshot = self.league('/seed', {'order': OPENING})
        self.league('/roster/entrant', {'entrant': 'A', 'eligible': False})
        self.assertEqual(self.league('/seeds')['snapshots'], [snapshot])
        self.assertEqual(snapshot['order'], ['A', 'C', 'D', 'B'])
        draw = self.league('/publish', {'snapshot': snapshot['snapshot']})
        self.assertEqual(draw['snapshot'], snapshot['snapshot'])
        self.assertEqual(draw['order'], ['A', 'C', 'D', 'B'])
        self.assertEqual([item['players'] for item in draw['claims']], [['A', 'B'], ['C', 'D']])

    def test_reject_duplicate_seed(self):
        response = self.league('/seed', {'order': ['A', 'C', 'D', 'A']}, status=400)
        self.assertEqual(response['error'], 'invalid_seeds')
        self.assertEqual(self.league('/seeds')['snapshots'], [])
        self.assertEqual(self.league('/publish', {'snapshot': 1}, status=404)['error'],
                         'snapshot_not_found')
        self.assertEqual(self.league('/draw', status=404)['error'], 'draw_not_found')
        self.assertEqual(self.count('court', 'court_tickets'), 0)

    def test_reject_ineligible_unknown_or_missing_seed(self):
        self.league('/roster/entrant', {'entrant': 'D', 'eligible': False})
        for order in (OPENING, ['A', 'C', 'X', 'B'], ['A', 'C', 'B']):
            with self.subTest(order=order):
                self.assertEqual(self.league('/seed', {'order': order}, status=400)['error'],
                                 'invalid_seeds')
        self.assertEqual(self.league('/seeds')['snapshots'], [])
        self.assertEqual(self.league('/draw', status=404)['error'], 'draw_not_found')

    def test_other_meet_cannot_publish_snapshot(self):
        snapshot = self.league('/seed', {'order': OPENING})
        error = self.league('/publish', {'meet': 'other-round', 'snapshot': snapshot['snapshot']},
                            status=404)
        self.assertEqual(error['error'], 'snapshot_not_found')
        self.assertEqual(self.league('/draw', status=404)['error'], 'draw_not_found')
