from app.court.receipts import ResultReceipt, get_result_receipt, get_start_receipt
from app.support import RuleError, encode


def record_result(db, meet, match, start_receipt, winner):
    start = get_start_receipt(db, meet, match=match)
    if start is None:
        raise RuleError('match_not_started')
    if start.receipt != start_receipt:
        raise RuleError('start_receipt_conflict')
    if winner not in start.players:
        raise RuleError('winner_outside_match')
    previous = get_result_receipt(db, meet, match)
    if previous is not None:
        if previous.winner != winner:
            raise RuleError('result_conflict')
        return previous
    result = ResultReceipt(meet, match, start.players, start.receipt, winner, f'result-{match}')
    db.execute('INSERT INTO court_results(meet, match, body) VALUES (?, ?, ?)',
               (meet, match, encode(result)))
    return result
