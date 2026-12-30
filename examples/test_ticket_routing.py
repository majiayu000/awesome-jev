"""Offline tests of request construction and application logic, NOT model quality."""
import copy
import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from http.client import HTTPResponse
from unittest.mock import patch, MagicMock
from urllib.error import HTTPError, URLError
import ticket_routing as demo


class RoutingTests(unittest.TestCase):
    def setUp(self):
        self.response = copy.deepcopy(demo.DEMO)
        self.answer = self.response["answers"]["department"]

    def test_payload_has_three_independent_question_types(self):
        payload = demo.make_payload("A ticket", "jev-latest")
        self.assertEqual(payload["state"], "A ticket")
        self.assertEqual({q["type"] for q in payload["questions"].values()}, {"choice", "score", "noul"})
        self.assertIn("other", payload["questions"]["department"]["criteria"])

    def test_input_bounds(self):
        for text in ("", "  ", "x" * 12001):
            with self.subTest(text_length=len(text)), self.assertRaises(ValueError):
                demo.make_payload(text, "jev-latest")

    def test_demo_output_write_or_flush_failure_is_reported(self):
        for boundary in ("write", "flush"):
            stream = MagicMock(wraps=io.StringIO())
            stream.encoding = "utf-8"
            getattr(stream, boundary).side_effect = OSError("synthetic output failure")
            with self.subTest(boundary=boundary), redirect_stdout(stream), \
                    redirect_stderr(io.StringIO()) as errors, patch.object(demo, "call_api") as api:
                self.assertEqual(demo.main([]), 2)
                self.assertEqual(json.loads(errors.getvalue()),
                                 {"queue": "human_review", "reason": "output_error"})
                api.assert_not_called()

    def test_missing_or_closed_stdout_is_an_output_error(self):
        closed = io.StringIO()
        closed.close()
        for stream in (None, closed):
            with self.subTest(stream=stream), patch.object(demo.sys, "stdout", stream), \
                    redirect_stderr(io.StringIO()) as errors, patch.object(demo, "call_api") as api:
                self.assertEqual(demo.main([]), 2)
                self.assertEqual(json.loads(errors.getvalue()),
                                 {"queue": "human_review", "reason": "output_error"})
                api.assert_not_called()

    def test_demo_proposes_billing(self):
        self.assertEqual(demo.propose_queue(self.response, 0.65)["queue"], "billing")

    def test_offline_choice_threshold_uses_consistent_confidence(self):
        with patch.object(demo, "call_api") as api, redirect_stdout(io.StringIO()) as output:
            self.assertEqual(demo.main(["--threshold", "0.8"]), 0)
            api.assert_not_called()
        report = json.loads(output.getvalue())
        answer = report["answers"]["department"]
        probs = answer["probabilities"]
        baseline = 1 / len(probs)
        self.assertAlmostEqual(answer["confidence"], (max(probs.values()) - baseline) / (1 - baseline))
        self.assertEqual(report["proposal"]["queue"], "billing")

    def test_offline_score_describes_its_rubric_and_distribution(self):
        with redirect_stdout(io.StringIO()) as output:
            self.assertEqual(demo.main([]), 0)
        score = json.loads(output.getvalue())["answers"]["frustration"]
        criteria = demo.make_payload(demo.SAMPLE, "jev-latest")["questions"]["frustration"]["criteria"]
        legend = {str(i): label for i, label in enumerate(criteria)}
        self.assertEqual(score["legend"], legend)
        probs = score["probabilities"]
        self.assertEqual(probs.keys(), legend.keys())
        self.assertTrue(all(demo.unit_interval(p) for p in probs.values()))
        self.assertAlmostEqual(sum(probs.values()), 1)
        self.assertAlmostEqual(score["score"], sum(int(i) * p for i, p in probs.items()))
        mode = int(max(probs, key=probs.get))
        spread = sum(abs(int(i) - mode) * p for i, p in probs.items())
        n = len(probs)
        uniform_spread = sum(abs(i - (n - 1) / 2) for i in range(n)) / n
        self.assertAlmostEqual(score["confidence"], max(0, 1 - spread / uniform_spread))

    def test_high_threshold_abstains(self):
        self.assertEqual(demo.propose_queue(self.response, 0.99)["queue"], "human_review")

    def test_other_abstains(self):
        self.answer.update(choice="other", probabilities={"billing": 0.05, "technical": 0.05, "other": 0.9})
        self.assertEqual(demo.propose_queue(self.response, 0.1)["reason"], "outside_supported_categories")

    def test_routing_does_not_break_a_top_probability_tie(self):
        for probs, confidence in (((0.5, 0.5, 0.0), 0.25),
                                  ((0.5, 0.0, 0.5), 0.25),
                                  ((1 / 3, 1 / 3, 1 / 3), 0.0)):
            distribution = dict(zip(demo.OPTIONS, probs))
            for choice, value in distribution.items():
                if value != max(probs):
                    continue
                with self.subTest(distribution=distribution, choice=choice):
                    self.answer.update(choice=choice, probabilities=distribution, confidence=confidence)
                    with patch.object(demo, "call_api", return_value=self.response), \
                            redirect_stdout(io.StringIO()) as output:
                        self.assertEqual(demo.main(["--live", "--threshold", str(confidence)]), 0)
                    report = json.loads(output.getvalue())
                    self.assertEqual(report["proposal"], {"queue": "human_review",
                                                         "reason": "tied_top_probability"})
                    self.assertEqual(report["answers"], self.response["answers"])

    def test_tie_policy_preserves_validation_and_close_unique_winners(self):
        self.answer.update(probabilities={"billing": 0.5, "technical": 0.5, "other": 0.0},
                           choice="other", confidence=0.25)
        self.assertEqual(demo.propose_queue(self.response, 0)["reason"], "invalid_response")
        self.answer.update(choice="billing", confidence=0.9)
        self.assertEqual(demo.propose_queue(self.response, 0)["reason"], "invalid_response")
        self.answer.update(probabilities={"billing": 0.50001, "technical": 0.49999, "other": 0.0},
                           confidence=0.250015)
        self.assertEqual(demo.propose_queue(self.response, 0.25)["queue"], "billing")

    def test_malformed_responses_abstain(self):
        for response in (None, [], {}, {"answers": []}, {"answers": {"department": "billing"}}):
            with self.subTest(response=response):
                self.assertEqual(demo.propose_queue(response, 0.65)["reason"], "invalid_response")

    def test_rejected_answers_are_not_echoed_by_the_cli(self):
        marker = "synthetic-provider-diagnostic"
        for answers in (marker, {"department": {"type": "unexpected", "detail": marker}}):
            with self.subTest(answers=answers), \
                    patch.dict(demo.os.environ, {"TYPESAFE_API_KEY": "offline-fixture"}), \
                    patch.object(demo.request, "build_opener") as transport, \
                    redirect_stdout(io.StringIO()) as output, redirect_stderr(io.StringIO()) as errors:
                body = json.dumps({"answers": answers}).encode("utf-8")
                transport.return_value.open.return_value.__enter__.return_value.getheader.return_value = None
                transport.return_value.open.return_value.__enter__.return_value.read.return_value = body
                self.assertEqual(demo.main(["--live"]), 2)
                report = json.loads(output.getvalue())
                self.assertEqual(report["proposal"], {"queue": "human_review", "reason": "invalid_response"})
                self.assertNotIn(marker, output.getvalue() + errors.getvalue())
                self.assertIsNone(report["answers"])

    def test_valid_answers_remain_available_on_an_expected_abstention(self):
        with redirect_stdout(io.StringIO()) as output:
            self.assertEqual(demo.main(["--threshold", "0.99"]), 0)
        report = json.loads(output.getvalue())
        self.assertEqual(report["proposal"]["reason"], "below_example_threshold")
        self.assertEqual(report["answers"], self.response["answers"])

    def test_live_report_round_trips_unicode_on_legacy_stdout(self):
        # Both text and member names must survive a pipe/console that cannot
        # represent them. Replacement characters and Python's \\U escapes are
        # not a lossless JSON serialization.
        self.response["answers"]["frustration"]["说明"] = "示例 😀"
        body = json.dumps(self.response, ensure_ascii=False).encode("utf-8")
        for encoding, policy in (("ascii", "strict"), ("cp1252", "replace"),
                                 ("ascii", "backslashreplace"), ("utf-8", "strict")):
            for threshold, queue in (("0.65", "billing"), ("0.99", "human_review")):
                with self.subTest(encoding=encoding, policy=policy, threshold=threshold):
                    raw = io.BytesIO()
                    with io.TextIOWrapper(raw, encoding=encoding, errors=policy, write_through=True) as stream, \
                            patch.dict(demo.os.environ, {"TYPESAFE_API_KEY": "offline-fixture"}), \
                            patch.object(demo.request, "build_opener") as transport, \
                            redirect_stdout(stream), redirect_stderr(io.StringIO()) as errors:
                        transport.return_value.open.return_value.__enter__.return_value.getheader.return_value = None
                        transport.return_value.open.return_value.__enter__.return_value.read.return_value = body
                        self.assertEqual(demo.main(["--live", "--threshold", threshold]), 0)
                        transport.return_value.open.assert_called_once()
                        serialized = raw.getvalue().decode(encoding)
                        if encoding == "utf-8":
                            self.assertIn("示例 😀", serialized)
                        report = json.loads(serialized)
                        self.assertEqual(report["answers"], self.response["answers"])
                        self.assertEqual(report["proposal"]["queue"], queue)
                        self.assertEqual(errors.getvalue(), "")

    def test_encodable_legacy_aliases_do_not_corrupt_live_report(self):
        for encoding in ("shift_jis", "euc_jp", "utf-8"):
            for value in ("¥100", "¥n", "‾"):
                with self.subTest(encoding=encoding, value=value):
                    self.response["answers"]["frustration"]["note"] = value
                    raw = io.BytesIO()
                    with io.TextIOWrapper(raw, encoding=encoding, write_through=True) as stream, \
                            patch.object(demo, "call_api", return_value=self.response), redirect_stdout(stream):
                        self.assertEqual(demo.main(["--live"]), 0)
                        report = json.loads(raw.getvalue().decode(encoding))
                    self.assertEqual(report["answers"], self.response["answers"])

    def test_unknown_choice_abstains(self):
        for choice in ("refund_money", [], None):
            self.answer["choice"] = choice
            self.assertEqual(demo.propose_queue(self.response, 0.65)["queue"], "human_review")

    def test_invalid_confidence_abstains(self):
        for value in (None, True, "0.9", float("nan"), float("inf"), -1, 2):
            with self.subTest(value=value):
                self.answer["confidence"] = value
                self.assertEqual(demo.propose_queue(self.response, 0.65)["queue"], "human_review")

    def test_invalid_distribution_abstains(self):
        for probabilities in ({}, {"billing": 1}, {"billing": 0.9, "technical": 0.9, "other": 0.9},
                              {"billing": True, "technical": 0, "other": 0},
                              {"billing": float("nan"), "technical": 0, "other": 0}):
            self.answer["probabilities"] = probabilities
            self.assertEqual(demo.propose_queue(self.response, 0.65)["reason"], "invalid_response")

    def test_out_of_range_json_integers_use_review_fallback(self):
        for field in ("confidence", "probabilities"):
            for value in (10**400, -(10**400)):
                with self.subTest(field=field, negative=value < 0):
                    response = copy.deepcopy(self.response)
                    department = response["answers"]["department"]
                    if field == "confidence":
                        department[field] = value
                    else:
                        department[field]["billing"] = value
                    wire = json.dumps(response).encode("utf-8")
                    with patch.dict(demo.os.environ, {"TYPESAFE_API_KEY": "offline-fixture"}), \
                            patch.object(demo.request, "build_opener") as opener, \
                            redirect_stdout(io.StringIO()) as output, redirect_stderr(io.StringIO()) as errors:
                        opener.return_value.open.return_value.__enter__.return_value.getheader.return_value = None
                        opener.return_value.open.return_value.__enter__.return_value.read.return_value = wire
                        self.assertEqual(demo.main(["--live"]), 2)
                    self.assertEqual(json.loads(output.getvalue())["proposal"],
                                     {"queue": "human_review", "reason": "invalid_response"})
                    self.assertEqual(errors.getvalue(), "")

    def test_cli_accepts_only_totals_within_the_inclusive_decimal_tolerance(self):
        # A single small reported probability varies; the .9 winner and .85
        # confidence stay consistent. Exercise the full CLI with mocked transport.
        for tail, valid in ((0.04899999999999999, False), (0.049, True),
                            (0.04900000000000001, True), (0.05, True),
                            (0.05099999999999999, True), (0.051, True),
                            (0.05100000000000001, False)):
            with self.subTest(tail=tail):
                self.answer["probabilities"]["other"] = tail
                wire = json.dumps(self.response).encode("utf-8")
                with patch.dict(demo.os.environ, {"TYPESAFE_API_KEY": "offline-fixture"}), \
                        patch.object(demo.request, "build_opener") as opener, \
                        redirect_stdout(io.StringIO()) as output:
                    opener.return_value.open.return_value.__enter__.return_value.getheader.return_value = None
                    opener.return_value.open.return_value.__enter__.return_value.read.return_value = wire
                    self.assertEqual(demo.main(["--live"]), 0 if valid else 2)
                    opener.return_value.open.assert_called_once()
                report = json.loads(output.getvalue())
                self.assertEqual(report["proposal"]["queue"], "billing" if valid else "human_review")
                self.assertEqual(report["answers"], self.response["answers"] if valid else None)

    def test_choice_must_match_distribution_maximum(self):
        self.answer["choice"] = "technical"
        self.assertEqual(demo.propose_queue(self.response, 0.65)["reason"], "invalid_response")

    def test_live_cli_checks_choice_confidence_against_the_distribution(self):
        cases = (
            # No clear winner, but the reported confidence would bypass the threshold.
            ((0.34, 0.33, 0.33), 0.99, 2, "invalid_response"),
            # A contradictory low confidence is a bad response, not normal abstention.
            ((0.90, 0.05, 0.05), 0.10, 2, "invalid_response"),
            # Confidence 0.70 implies a top probability of 0.80. Exactly one
            # percentage point either way is allowed; values outside it are not.
            ((0.79, 0.11, 0.10), 0.70, 0, "proposed_only_not_executed"),
            ((0.81, 0.10, 0.09), 0.70, 0, "proposed_only_not_executed"),
            ((0.7899999999999999, 0.11, 0.10), 0.70, 2, "invalid_response"),
            ((0.8100000000000002, 0.10, 0.09), 0.70, 2, "invalid_response"),
            # Rounded values from the published three-option example remain usable.
            ((0.67, 0.20, 0.13), 0.50, 0, "proposed_only_not_executed"),
            ((0.40, 0.30, 0.30), 0.10, 0, "below_example_threshold"),
        )
        for distribution, confidence, status, reason in cases:
            with self.subTest(distribution=distribution, confidence=confidence):
                self.answer.update(probabilities=dict(zip(demo.OPTIONS, distribution)), confidence=confidence)
                wire = json.dumps(self.response).encode("utf-8")
                with patch.dict(demo.os.environ, {"TYPESAFE_API_KEY": "offline-fixture"}), \
                        patch.object(demo.request, "build_opener") as opener, \
                        redirect_stdout(io.StringIO()) as output:
                    opener.return_value.open.return_value.__enter__.return_value.getheader.return_value = None
                    opener.return_value.open.return_value.__enter__.return_value.read.return_value = wire
                    self.assertEqual(demo.main(["--live", "--threshold", "0.5"]), status)
                    opener.return_value.open.assert_called_once()
                report = json.loads(output.getvalue())
                self.assertEqual(report["proposal"]["reason"], reason)
                self.assertEqual(report["answers"], None if status else self.response["answers"])

    def test_wrong_answer_type_abstains(self):
        self.answer["type"] = "noul"
        self.assertEqual(demo.propose_queue(self.response, 0.65)["reason"], "invalid_response")

    def test_invalid_thresholds_rejected(self):
        for value in (-0.1, 1.1, float("nan"), True):
            with self.assertRaises(ValueError):
                demo.propose_queue(self.response, value)

    def test_cli_validates_threshold_before_a_live_attempt(self):
        for value in ("-1e-400", "1.0000000000000001", "NaN", "Infinity", "0__1"):
            with self.subTest(value=value), patch.object(demo, "call_api") as api, \
                    redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as stopped:
                    demo.main(["--live", "--threshold=" + value])
                self.assertEqual(stopped.exception.code, 2)
                api.assert_not_called()

    def test_cli_does_not_round_a_minimum_below_the_requested_value(self):
        for value, queue, effective in (
                ("0.84999999999999999", "billing", 0.85),
                ("0.85", "billing", 0.85),
                ("0.85000000000000001", "human_review", 0.8500000000000001),
                ("1e-400", "billing", 5e-324),
                ("0", "billing", 0), ("1", "human_review", 1)):
            with self.subTest(value=value), redirect_stdout(io.StringIO()) as output:
                self.assertEqual(demo.main(["--threshold=" + value]), 0)
                report = json.loads(output.getvalue())
                self.assertEqual(report["proposal"]["queue"], queue)
                self.assertEqual(report["threshold"], effective)

    def test_demo_never_calls_api(self):
        with patch.object(demo, "call_api") as api, redirect_stdout(io.StringIO()) as output:
            self.assertEqual(demo.main([]), 0)
            api.assert_not_called()
            self.assertIn("demo_fixture_not_a_model_result", output.getvalue())

    def test_live_mode_requires_the_full_flag(self):
        # Never interpret a long-option prefix as permission for a billable call.
        for prefix in ("--l", "--li", "--liv"):
            with self.subTest(prefix=prefix), patch.object(demo, "call_api", return_value=self.response) as api, \
                    redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as error:
                    demo.main([prefix])
                self.assertEqual(error.exception.code, 2)
                api.assert_not_called()

    def test_model_selection_requires_live_mode(self):
        for flag in (["--model", "synthetic-pinned"], ["--model=jev-latest"]):
            with self.subTest(flag=flag), patch.object(demo, "call_api") as api, \
                    redirect_stdout(io.StringIO()) as output, redirect_stderr(io.StringIO()) as errors:
                with self.assertRaises(SystemExit) as failure:
                    demo.main(flag)
                self.assertEqual(failure.exception.code, 2)
                self.assertIn("--model requires --live", errors.getvalue())
                self.assertEqual(output.getvalue(), "")
                api.assert_not_called()

    def test_live_model_selection_and_default_reach_the_request(self):
        for flags, expected in (([], "jev-latest"), (["--model", "synthetic-pinned"], "synthetic-pinned")):
            with self.subTest(flags=flags), patch.object(demo, "call_api", return_value=self.response) as api, \
                    redirect_stdout(io.StringIO()):
                self.assertEqual(demo.main(["--live", *flags]), 0)
                self.assertEqual(api.call_args.args[0]["model"], expected)

    def test_report_records_the_requested_model_only_for_live_runs(self):
        for flags, expected in (([], None), (["--live"], "jev-latest"),
                                (["--live", "--model", "synthetic-pinned"], "synthetic-pinned")):
            with self.subTest(flags=flags), patch.object(demo, "call_api", return_value=self.response) as api, \
                    redirect_stdout(io.StringIO()) as output:
                self.assertEqual(demo.main(flags), 0)
                report = json.loads(output.getvalue())
                self.assertEqual(report["requested_model"], expected)
                self.assertEqual(report["proposal"]["queue"], "billing")
                if expected is None:
                    api.assert_not_called()
                else:
                    api.assert_called_once()
                    self.assertEqual(api.call_args.args[0]["model"], report["requested_model"])

    def test_demo_rejects_custom_ticket(self):
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            demo.main(["--ticket", "Do not pretend this was classified"])

    def test_live_missing_key_fails_without_network(self):
        with patch.dict(demo.os.environ, {}, clear=True), redirect_stderr(io.StringIO()), patch.object(demo.request, "build_opener") as opener:
            self.assertEqual(demo.main(["--live"]), 2)
            opener.assert_not_called()

    def test_http_error_does_not_leak_provider_body(self):
        body = io.BytesIO(b"secret-provider-body")
        exc = HTTPError(demo.ENDPOINT, 401, "secret-provider-message", {}, body)
        with patch.object(demo, "call_api", side_effect=exc), redirect_stderr(io.StringIO()) as output:
            self.assertEqual(demo.main(["--live"]), 2)
            self.assertIn("http_401", output.getvalue())
            self.assertNotIn("secret-provider-message", output.getvalue())
            self.assertNotIn("secret-provider-body", output.getvalue())
        self.assertTrue(body.closed)

    def test_network_error_abstains(self):
        with patch.object(demo, "call_api", side_effect=URLError("private-detail")), redirect_stderr(io.StringIO()) as output:
            self.assertEqual(demo.main(["--live"]), 2)
            self.assertIn("network_or_timeout", output.getvalue())
            self.assertNotIn("private-detail", output.getvalue())

    def test_http_protocol_errors_abstain_without_retry(self):
        cases = {
            "truncated_chunk": b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n5\r\nxy",
            "invalid_status": b"offline invalid status line\r\n",
        }
        for label, wire in cases.items():
            with self.subTest(label=label):
                # Exercise the standard HTTP parser and the CLI without opening a socket.
                sock = MagicMock()
                sock.makefile.return_value = io.BytesIO(wire)

                def open_response(*args, **kwargs):
                    response = HTTPResponse(sock)
                    response.begin()
                    return response

                stdout, stderr = io.StringIO(), io.StringIO()
                with patch.dict(demo.os.environ, {"TYPESAFE_API_KEY": "offline-fixture"}), \
                        patch.object(demo.request.OpenerDirector, "open", side_effect=open_response) as transport, \
                        redirect_stdout(stdout), redirect_stderr(stderr):
                    self.assertEqual(demo.main(["--live"]), 2)
                transport.assert_called_once()
                self.assertEqual(stdout.getvalue(), "")
                self.assertEqual(json.loads(stderr.getvalue()), {"queue": "human_review", "reason": "network_or_timeout"})

    def test_processing_and_partial_responses_do_not_route_a_ticket(self):
        body = json.dumps(self.response).encode("utf-8")
        for status in (200, 202, 206):
            with self.subTest(status=status):
                extra = (f"Content-Range: bytes 0-{len(body) - 1}/{len(body) + 1}\r\n"
                         if status == 206 else "")
                headers = f"HTTP/1.1 {status} Fixture\r\n{extra}Content-Length: {len(body)}\r\n\r\n"
                sock = MagicMock()
                sock.makefile.return_value = io.BytesIO(headers.encode("ascii") + body)
                response = HTTPResponse(sock)
                response.begin()
                with patch.dict(demo.os.environ, {"TYPESAFE_API_KEY": "offline-fixture"}), \
                        patch.object(demo.request.OpenerDirector, "open", return_value=response) as transport, \
                        redirect_stdout(io.StringIO()) as output, redirect_stderr(io.StringIO()) as errors:
                    code = demo.main(["--live"])
                transport.assert_called_once()
                self.assertTrue(response.isclosed())
                if status == 200:
                    self.assertEqual(code, 0)
                    self.assertEqual(json.loads(output.getvalue())["proposal"]["queue"], "billing")
                    self.assertEqual(errors.getvalue(), "")
                else:
                    self.assertEqual(code, 2)
                    self.assertEqual(output.getvalue(), "")
                    self.assertEqual(json.loads(errors.getvalue()),
                                     {"queue": "human_review", "reason": f"http_{status}"})

    def test_only_complete_http_bodies_reach_routing(self):
        body = json.dumps(self.response).encode("utf-8")
        # The JSON is already complete even in the truncated fixture: only
        # the advertised byte count distinguishes it from a full response.
        length = str(len(body)).encode("ascii")
        chunk = b"%x\r\n" % len(body) + body + b"\r\n0\r\n\r\n"
        cases = (
            ("truncated", b"Content-Length: %d\r\n" % (len(body) + 17), body, "network_or_timeout"),
            ("fixed", b"Content-Length: " + length + b"\r\n", body, None),
            ("equal_lengths", b"Content-Length: " + length + b", " + length + b"\r\n", body, None),
            ("eof", b"", body, None),
            ("chunked", b"Transfer-Encoding: chunked\r\n", chunk, None),
            ("at_limit", b"Content-Length: 1000000\r\n", body.ljust(1_000_000), None),
            ("over_limit", b"", body.ljust(1_000_001), "configuration_or_response_error"),
        )
        for name, headers, data, reason in cases:
            with self.subTest(name=name):
                sock = MagicMock()
                sock.makefile.return_value = io.BytesIO(b"HTTP/1.1 200 OK\r\n" + headers + b"\r\n" + data)
                response = HTTPResponse(sock)
                response.begin()
                with patch.dict(demo.os.environ, {"TYPESAFE_API_KEY": "offline-fixture"}), \
                        patch.object(demo.request.OpenerDirector, "open", return_value=response) as transport, \
                        redirect_stdout(io.StringIO()) as output, redirect_stderr(io.StringIO()) as errors:
                    code = demo.main(["--live"])
                transport.assert_called_once()
                if reason:
                    self.assertEqual(code, 2)
                    self.assertEqual(output.getvalue(), "")
                    self.assertEqual(json.loads(errors.getvalue()), {"queue": "human_review", "reason": reason})
                else:
                    self.assertEqual(code, 0, errors.getvalue())
                    self.assertEqual(json.loads(output.getvalue())["proposal"]["queue"], "billing")
                    self.assertEqual(errors.getvalue(), "")

    def test_unsupported_or_ambiguous_transfer_framing_never_routes(self):
        body = json.dumps(self.response).encode("utf-8")
        chunk = b"%x\r\n" % len(body) + body + b"\r\n0\r\n\r\n"
        cases = (
            ("unsupported", b"HTTP/1.1", b"Transfer-Encoding: gzip\r\n", body, False),
            ("compound", b"HTTP/1.1", b"Transfer-Encoding: gzip, chunked\r\n", body, False),
            ("duplicate", b"HTTP/1.1", b"Transfer-Encoding: chunked\r\nTransfer-Encoding: gzip\r\n", chunk, False),
            ("unrecognized_whitespace", b"HTTP/1.1", b"Transfer-Encoding: chunked \r\n", body, False),
            ("empty", b"HTTP/1.1", b"Transfer-Encoding:\r\n", body, False),
            ("both", b"HTTP/1.1", b"Transfer-Encoding: chunked\r\nContent-Length: %d\r\n" % len(body), chunk, False),
            ("http_1_0", b"HTTP/1.0", b"Transfer-Encoding: chunked\r\n", chunk, False),
            ("chunked_case", b"HTTP/1.1", b"Transfer-Encoding: ChUnKeD\r\n", chunk, True),
        )
        for name, version, headers, data, valid in cases:
            with self.subTest(name=name):
                sock = MagicMock()
                sock.makefile.return_value = io.BytesIO(version + b" 200 OK\r\n" + headers + b"\r\n" + data)
                response = HTTPResponse(sock)
                response.begin()
                with patch.dict(demo.os.environ, {"TYPESAFE_API_KEY": "offline-fixture"}), \
                        patch.object(demo.request.OpenerDirector, "open", return_value=response) as transport, \
                        redirect_stdout(io.StringIO()) as output, redirect_stderr(io.StringIO()) as errors:
                    code = demo.main(["--live"])
                transport.assert_called_once()
                self.assertTrue(response.isclosed())
                if valid:
                    self.assertEqual(code, 0, errors.getvalue())
                    self.assertEqual(json.loads(output.getvalue())["proposal"]["queue"], "billing")
                    self.assertEqual(errors.getvalue(), "")
                else:
                    self.assertEqual(code, 2)
                    self.assertEqual(output.getvalue(), "")
                    self.assertEqual(json.loads(errors.getvalue()),
                                     {"queue": "human_review", "reason": "network_or_timeout"})

    def test_transport_uses_fixed_endpoint_and_bounded_timeout(self):
        opener = MagicMock()
        opener.open.return_value.__enter__.return_value.getheader.return_value = None
        opener.open.return_value.__enter__.return_value.read.return_value = b'{"answers":{}}'
        with patch.object(demo.request, "build_opener", return_value=opener):
            self.assertEqual(demo.call_api(demo.make_payload("test", "jev-latest"), "test-key"), {"answers": {}})
        args, kwargs = opener.open.call_args
        self.assertEqual(args[0].full_url, demo.ENDPOINT)
        self.assertEqual(args[0].method, "POST")
        self.assertEqual(kwargs["timeout"], 20)
        self.assertEqual(args[0].get_header("Authorization"), "Bearer test-key")

    def test_wire_response_rejects_duplicate_members_before_routing(self):
        # Construct the wire text directly: a Python dict cannot retain duplicate keys.
        wire = json.dumps(self.response)
        cases = {
            "valid": wire,
            "choice_last_billing": wire.replace('"choice": "billing"', '"choice": "other", "choice": "billing"'),
            "choice_last_other": wire.replace('"choice": "billing"', '"choice": "billing", "choice": "other"'),
            "whole_department": wire.replace('"department": {', '"department": null, "department": {'),
            "probability": wire.replace('"billing": 0.9', '"billing": 0, "billing": 0.9'),
        }
        for name, body in cases.items():
            with self.subTest(case=name), \
                    patch.dict(demo.os.environ, {"TYPESAFE_API_KEY": "offline-fixture"}), \
                    patch.object(demo.request, "build_opener") as transport, \
                    redirect_stdout(io.StringIO()) as output, redirect_stderr(io.StringIO()) as errors:
                opener = transport.return_value
                opener.open.return_value.__enter__.return_value.getheader.return_value = None
                opener.open.return_value.__enter__.return_value.read.return_value = body.encode("utf-8")
                code = demo.main(["--live"])
                opener.open.assert_called_once()
                if name == "valid":
                    self.assertEqual(code, 0)
                    self.assertEqual(json.loads(output.getvalue())["proposal"]["queue"], "billing")
                    self.assertEqual(errors.getvalue(), "")
                else:
                    self.assertEqual(code, 2)
                    self.assertEqual(output.getvalue(), "")
                    self.assertEqual(json.loads(errors.getvalue()), {
                        "queue": "human_review", "reason": "configuration_or_response_error",
                    })

    def test_wire_response_must_be_json_before_routing(self):
        # Include an otherwise valid Choice; unused metadata is still part of the JSON document.
        for token, valid in (("NaN", False), ("Infinity", False), ("-Infinity", False),
                             ('"NaN"', True), ('"Infinity"', True), ("null", True), ("0.5", True)):
            with self.subTest(token=token), \
                    patch.dict(demo.os.environ, {"TYPESAFE_API_KEY": "offline-fixture"}), \
                    patch.object(demo.request, "build_opener") as transport, \
                    redirect_stdout(io.StringIO()) as output, redirect_stderr(io.StringIO()) as errors:
                body = '{"metadata":{"value":' + token + '},"answers":' + json.dumps(self.response["answers"]) + '}'
                opener = transport.return_value
                opener.open.return_value.__enter__.return_value.getheader.return_value = None
                opener.open.return_value.__enter__.return_value.read.return_value = body.encode("utf-8")
                code = demo.main(["--live"])
                opener.open.assert_called_once()
                if valid:
                    self.assertEqual(code, 0)
                    self.assertEqual(json.loads(output.getvalue())["proposal"]["queue"], "billing")
                    self.assertEqual(errors.getvalue(), "")
                else:
                    self.assertEqual(code, 2)
                    self.assertEqual(output.getvalue(), "")
                    self.assertEqual(json.loads(errors.getvalue()), {
                        "queue": "human_review", "reason": "configuration_or_response_error",
                    })

    def test_decoder_or_report_recursion_abstains_without_traceback(self):
        # Interpreter recursion limits differ. Inject the failure at the
        # actual decoder/encoder boundaries instead of assuming a fixed depth.
        for boundary in ("call_api", "print_report"):
            with self.subTest(boundary=boundary), \
                    patch.object(demo, boundary, side_effect=RecursionError("synthetic limit")), \
                    redirect_stdout(io.StringIO()) as output, redirect_stderr(io.StringIO()) as errors:
                args = ["--live"] if boundary == "call_api" else []
                self.assertEqual(demo.main(args), 2)
                self.assertEqual(output.getvalue(), "")
                self.assertEqual(json.loads(errors.getvalue()), {
                    "queue": "human_review", "reason": "configuration_or_response_error",
                })

    def test_redirects_are_refused(self):
        self.assertIsNone(demo.NoRedirect().redirect_request(None, None, 302, "", {}, "https://example.org"))


if __name__ == "__main__":
    unittest.main()
