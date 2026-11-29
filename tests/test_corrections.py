from app.http import Unavailable
from tests.support import LeagueCase, OPENING, REPLACEMENT, SWAP, emit_scenario


class CorrectionTests(LeagueCase):
    def lose_start_response(self, ticket):
        request = self.start_input(ticket)
        self.site.discard_next('/start')
        with self.assertRaises(Unavailable):
            self.call('relay', '/start', request)
        return self.court('/start/by-request', request_id=request['request_id'])

    def test_swap_live_pair(self):
        original, (ab, cd) = self.semis()
        first = self.lose_start_response(ab)
        self.site.online(False)
        correction = self.correct(SWAP)
        self.site.online(True)
        self.assertEqual(correction['state'], 'confirmed')
        revised = self.league('/draw')
        self.assertEqual(revised, correction['draw'])
        self.assertEqual(revised['revision'], original['revision'] + 1)
        self.assertEqual([item['match'] for item in revised['claims']], [cd['match'], ab['match']])
        self.assertEqual([item['players'] for item in revised['claims']], [['C', 'D'], ['A', 'B']])
        self.assertEqual(first, self.court('/start', self.start_input(ab)))
        self.assertEqual(ab, self.ticket(ab['match']))
        ab_result = self.result(first, 'A')
        cd_result = self.result(self.start(cd), 'C')
        final = self.league('/final', {'receipts': [ab_result, cd_result]})
        self.assertEqual(final['players'], ['C', 'A'], '晋级签位与当前正式签表不符')
        self.assertEqual(final['origins'], [
            {'slot': 'left', 'winner': 'C', 'match': cd['match'], 'receipt': cd_result['receipt']},
            {'slot': 'right', 'winner': 'A', 'match': ab['match'], 'receipt': ab_result['receipt']},
        ])
        self.assertEqual(first, self.court('/start', match=ab['match']))
        self.assertEqual(self.count('court', 'court_starts'), 2)
        emit_scenario('v3', {'opening': OPENING, 'correction': SWAP, 'winners': ['A', 'C']},
                      {'pairs': [['C', 'D'], ['A', 'B']], 'kept_original_ids': True},
                      {'pairs': [item['players'] for item in revised['claims']],
                       'kept_original_ids': [item['match'] for item in revised['claims']]
                       == [cd['match'], ab['match']]},
                      {'final': ['C', 'A'], 'ab_start_unchanged': True},
                      {'final': final['players'], 'ab_start_unchanged': first ==
                       self.court('/start', match=ab['match'])},
                      ['app/draw/corrections.py', 'app/draw/claims.py',
                       'app/advancement/winners.py', 'app/court/starts.py'],
                      '手算新左右对阵，按原实开查回 AB 并把两场实际胜者放入新位')

    def test_started_pair_blocks_replacement(self):
        original, (ab, cd) = self.semis()
        start = self.lose_start_response(ab)
        self.site.online(False)
        pending = self.correct(REPLACEMENT, status=202)
        self.assertEqual(pending['state'], 'pending')
        self.assertEqual(self.league('/draw'), original)
        self.assertEqual(self.league('/correction', number='correction-1'), pending)
        self.assertEqual(self.correct(REPLACEMENT, number='another', status=409)['error'],
                         'correction_in_progress')
        self.site.restart()
        self.assertEqual(self.league('/draw'), original)
        self.assertEqual(self.league('/correction', number='correction-1'), pending)
        self.assertEqual(self.correct(SWAP, status=409)['error'], 'request_mismatch')
        self.site.online(True)
        rejected = self.correct(REPLACEMENT, status=409)
        self.assertEqual(rejected['state'], 'conflict')
        self.assertEqual(rejected['starts'], [start])
        self.assertEqual(self.league('/draw'), original)
        self.assertEqual(self.league('/correction', number='correction-1'), rejected)
        self.assertEqual(self.correct(REPLACEMENT, status=409), rejected)
        self.assertEqual(self.court('/start', self.start_input(ab)), start)
        self.assertEqual(self.start(cd)['match'], cd['match'])
        self.assertEqual(self.count('court', 'court_starts'), 2)

    def test_replaced_ticket_cannot_start(self):
        original, (ab, cd) = self.semis()
        confirmed = self.correct(REPLACEMENT)
        revised = self.league('/draw')
        self.assertEqual(confirmed['draw'], revised)
        self.assertEqual([item['players'] for item in revised['claims']], [['A', 'D'], ['B', 'C']])
        self.assertTrue({item['match'] for item in original['claims']}.isdisjoint(
            item['match'] for item in revised['claims']))
        for old in (ab, cd):
            self.assertEqual(self.league('/ticket', {'match': old['match']}, status=404)['error'],
                             'official_match_not_found')
        new_ticket = self.ticket(revised['claims'][0]['match'])
        self.site.stop('league')
        for old in (ab, cd):
            rejected = self.court('/start', self.start_input(old), status=409)
            self.assertEqual(rejected['error'], 'ticket_retired', '已替换原单仍有首次实开资格')
            self.assertIsNone(self.court('/match', match=old['match'])['start'])
            self.assertEqual(self.court('/ticket', match=old['match']), old)
        self.assertEqual(self.count('court', 'court_starts'), 0)
        self.assertEqual(self.start(new_ticket)['players'], ['A', 'D'])

    def test_same_pairs_keep_original_ticket_order(self):
        old, (ab, cd) = self.semis()
        change = self.correct(['B', 'D', 'C', 'A'])
        claims = change['draw']['claims']
        self.assertEqual([claim['players'] for claim in claims], [['B', 'A'], ['D', 'C']])
        self.assertEqual([claim['match'] for claim in claims],
                         [claim['match'] for claim in old['claims']])
        self.assertEqual(self.ticket(ab['match']), ab)
        self.assertEqual(self.ticket(cd['match']), cd)
        self.assertEqual(self.start(ab)['players'], ['A', 'B'])
