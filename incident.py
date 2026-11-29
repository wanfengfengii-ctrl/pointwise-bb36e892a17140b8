"""Repeat the two shift incidents over the existing HTTP test relay."""
import unittest

from app.http import Unavailable, exchange
from tests.support import LeagueCase, REPLACEMENT, SWAP


def report(case, expected, actual, *, incident=False):
    label = "BRACKET_CORRECTION_INCIDENT" if incident else "BRACKET_CORRECTION_CHECK"
    print(f"{label} {case}: expected={expected!r} actual={actual!r}", flush=True)


class BracketIncident(LeagueCase):
    def test_swapped_semifinal_results_follow_the_matches(self):
        old, (ab, cd) = self.semis()
        request = self.start_input(ab)
        self.site.discard_next("/start")
        with self.assertRaises(Unavailable):
            self.call("relay", "/start", request)
        self.site.online(False)
        revised = self.correct(SWAP)["draw"]
        self.site.online(True)
        self.assertEqual(revised, self.league("/draw"))
        self.assertEqual(revised["revision"], old["revision"] + 1)
        self.assertEqual([claim["match"] for claim in revised["claims"]], [cd["match"], ab["match"]])
        first = self.court("/start/by-request", request_id=request["request_id"])
        self.assertEqual(self.start(ab), first)
        self.assertEqual(self.ticket(ab["match"]), ab)
        a = self.result(first, "A")
        c = self.result(self.start(cd), "C")
        final = self.league("/final", {"receipts": [a, c]})
        observed = (final["players"], [item["match"] for item in final["origins"]])
        expected = (["C", "A"], [cd["match"], ab["match"]])
        report("swapped-semifinals", expected, observed,
               incident=observed == (["A", "C"], [ab["match"], cd["match"]]))
        self.assertEqual(observed, expected)
        self.assertEqual([item["receipt"] for item in final["origins"]], [c["receipt"], a["receipt"]])
        self.result(self.start(self.ticket(final["match"])), "A")
        book = self.league("/close", {"request_id": "close-swapped"})
        self.assertEqual(book["champion"]["final_slot"], "right")
        self.assertEqual(book["champion"]["semifinal_match"], ab["match"])
        self.site.restart()
        self.assertEqual(self.league("/book", book=book["book"]), book)
        self.assertEqual(self.league("/book/match", book=book["book"], match=ab["match"])["start"], first)
        self.assertEqual(self.count("court", "court_starts"), 3)

    def test_replacement_prevents_both_offline_old_starts(self):
        _, old_tickets = self.semis()
        corrected = self.correct(REPLACEMENT)
        revised = self.league("/draw")
        self.assertEqual(corrected["draw"], revised)
        self.assertEqual([claim["players"] for claim in revised["claims"]], [["A", "D"], ["B", "C"]])
        new_ticket = self.ticket(revised["claims"][0]["match"])
        self.site.restart()
        self.assertEqual(self.correct(REPLACEMENT), corrected)
        self.site.stop("league")
        observations = []
        for ticket in old_tickets:
            body = {"meet": self.meet, **self.start_input(ticket)}
            status, reply = exchange(self.site.url("court"), "/start", body)
            actual = self.court("/match", match=ticket["match"])["start"]
            late_start = (status == 200 and actual == reply and reply.get("match") == ticket["match"]
                          and bool(reply.get("receipt")))
            observed = (status, reply.get("error"), actual)
            expected = (409, "ticket_retired", None)
            report("replaced-ticket-" + ticket["match"], expected, observed, incident=late_start)
            observations.append(observed)
        self.assertEqual(observations, [(409, "ticket_retired", None)] * len(old_tickets))
        self.assertEqual(self.count("court", "court_starts"), 0)
        self.assertEqual(self.start(new_ticket)["players"], ["A", "D"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
