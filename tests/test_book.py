from tests.support import LeagueCase, OPENING, emit_scenario


class BookTests(LeagueCase):
    def test_restart_reclaims_original_book(self):
        draw, final, semi_results = self.final_from_semis()
        self.assertEqual(final['players'], ['A', 'C'])
        cd_result = semi_results[1]
        final_ticket = self.ticket(final['match'])
        self.assertEqual(final_ticket['origins'], final['origins'])
        self.assertEqual(self.ticket(final['match']), final_ticket)
        self.assertEqual(self.count('league', 'final_issues'), 1)
        last_start = self.start(final_ticket)
        last_result = self.result(last_start, 'C')
        book = self.league('/close', {'request_id': 'end-shift'})
        expected = {'winner': 'C', 'final_match': final['match'], 'final_receipt': last_result['receipt'],
                    'final_slot': 'right', 'semifinal_match': cd_result['match'],
                    'semifinal_receipt': cd_result['receipt']}
        self.assertEqual(book['champion'], expected)
        self.assertEqual(book['draw'], draw)
        self.assertEqual(book['final'], final)
        self.assertEqual([item['result'] for item in book['matches']], [*semi_results, last_result])
        self.site.restart()
        self.site.online(False)
        read = self.league('/book', book=book['book'])
        self.assertEqual(read, book)
        self.assertEqual(self.league('/close', {'request_id': 'end-shift'}), book)
        self.assertEqual(self.league('/close', {'request_id': 'other-shift'}, status=409)['error'],
                         'already_sealed')
        final_copy = self.league('/book/match', book=book['book'], match=final['match'])
        self.assertEqual(final_copy['start'], last_start)
        self.assertEqual(final_copy['result'], last_result)
        self.assertEqual(self.court('/start/by-request', request_id=last_start['request_id']), last_start)
        self.assertEqual(self.start(final_ticket), last_start)
        count = self.count('league', 'books')
        self.assertEqual(count, 1)
        self.assertEqual(self.count('league', 'book_reads'), 2)
        self.assertEqual(self.count('court', 'court_starts'), 3)
        self.assertEqual(self.league('/book', book='unknown', status=404)['error'], 'book_not_found')
        self.assertEqual(self.league('/book/match', book=book['book'], match='unknown',
                                     status=404)['error'], 'book_match_not_found')
        emit_scenario('v7', {'order': OPENING, 'semi_winners': ['A', 'C'], 'final_winner': 'C'},
                      {'winner': 'C', 'final_slot': 'right', 'semi_players': ['C', 'D']},
                      {'winner': book['champion']['winner'], 'final_slot': book['champion']['final_slot'],
                       'semi_players': next(item['result']['players'] for item in book['matches']
                                            if item['result']['match'] == book['champion']['semifinal_match'])},
                      {'same_book': True, 'same_final_result': True, 'sealed_count': 1},
                      {'same_book': book == read, 'same_final_result': last_result == final_copy['result'],
                       'sealed_count': count},
                      ['app/advancement/final_draw.py', 'app/records/champion.py',
                       'app/records/book.py', 'app/records/lookup.py'],
                      'C 赢下决赛，须沿右位追溯 CD；重开后比较固定原件和数据库封册数量')

    def test_wait_for_final_result(self):
        _, final, _ = self.final_from_semis()
        final_start = self.start(self.ticket(final['match']))
        response = self.league('/close', {'request_id': 'closing'}, status=202)
        self.assertEqual(response, {'state': 'waiting', 'missing': [final['match']]})
        self.assertEqual(self.count('league', 'books'), 0)
        self.assertEqual(self.league('/book', book='book-1', status=404)['error'], 'book_not_found')
        final_result = self.result(final_start, 'A')
        book = self.league('/close', {'request_id': 'closing'})
        self.assertEqual(book['champion']['winner'], 'A')
        self.assertEqual(book['matches'][2]['result'], final_result)
        self.assertEqual(self.count('league', 'books'), 1)
