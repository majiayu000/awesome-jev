"""A dependency-free Jev tutorial. Demo mode never calls an API.

API contract: https://docs.typesafe.ai/introduction/quickstart
Python 3.10+. This program prints a proposed queue; it does not act on a ticket.
"""
from __future__ import annotations

import argparse
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from http.client import HTTPException
import json
import math
import os
import sys
from typing import Any
from urllib import error, request

ENDPOINT = "https://api.typesafe.ai/v1/systemone"
SAMPLE = "I was charged twice for my subscription. Please check the duplicate charge."
OPTIONS = {
    "billing": "Charges, invoices, payments or subscriptions.",
    "technical": "Bugs, errors or integration failures.",
    "other": "Anything outside these categories, ambiguous or insufficient information.",
}
FRUSTRATION_LEVELS = ("Calm and factual", "Frustrated but civil", "Very angry")

# Hand-authored fixture, NOT an observed model response or an accuracy claim.
DEMO = {
    "answers": {
        "department": {
            "type": "choice", "choice": "billing",
            "probabilities": {"billing": 0.90, "technical": 0.05, "other": 0.05},
            "confidence": 0.85,
        },
        "frustration": {
            "type": "score", "score": 0.4, "confidence": 0.4,
            "legend": {str(i): level for i, level in enumerate(FRUSTRATION_LEVELS)},
            "probabilities": {"0": 0.6, "1": 0.4, "2": 0.0},
        },
        "urgent": {"type": "noul", "noul": 0.2},
    }
}


def unit_interval(value: Any) -> bool:
    # A bounded comparison also rejects NaN/infinity without converting integers to float.
    return type(value) in (int, float) and 0 <= value <= 1


def make_payload(ticket: str, model: str) -> dict[str, Any]:
    if not ticket.strip() or len(ticket) > 12000:
        raise ValueError("Ticket must contain 1-12000 characters (tutorial limit).")
    if not model.strip():
        raise ValueError("Model name must not be empty.")
    return {
        "model": model,
        "state": ticket,
        "questions": {
            "department": {
                "type": "choice",
                "instructions": "Which support team should handle the customer's message?",
                "criteria": OPTIONS.copy(),
            },
            "frustration": {
                "type": "score",
                "instructions": "How frustrated does the customer sound?",
                "criteria": list(FRUSTRATION_LEVELS),
            },
            "urgent": {
                "type": "noul",
                "instructions": "Does the message explicitly describe a time-sensitive problem?",
            },
        },
    }


def propose_queue(response: Any, threshold: float) -> dict[str, str]:
    """Validate the consumed Choice fields; abstain on malformed/uncertain results."""
    if not unit_interval(threshold):
        raise ValueError("Threshold must be a finite number from 0 to 1.")
    fallback = {"queue": "human_review", "reason": "invalid_response"}
    if not isinstance(response, dict) or not isinstance(response.get("answers"), dict):
        return fallback
    answer = response["answers"].get("department")
    if not isinstance(answer, dict) or answer.get("type") != "choice":
        return fallback
    choice, confidence = answer.get("choice"), answer.get("confidence")
    probabilities = answer.get("probabilities")
    if not isinstance(choice, str) or choice not in OPTIONS or not unit_interval(confidence):
        return fallback
    if not isinstance(probabilities, dict) or set(probabilities) != set(OPTIONS):
        return fallback
    if not all(unit_interval(value) for value in probabilities.values()):
        return fallback
    # Sum the displayed decimal probabilities exactly at the inclusive rounding boundary.
    total = sum(Fraction(str(value)) for value in probabilities.values())
    if abs(total - 1) > Fraction(1, 1000):
        return fallback
    top = max(probabilities.values())
    if probabilities[choice] != top:
        return fallback
    # Choice confidence is the top probability rescaled from uniform to certain.
    # Allow a percentage point of rounding in the probability comparison.
    # Compare in decimal and multiply through by the option count so that
    # neither a repeating baseline (1/3) nor a binary float moves the boundary.
    count = len(probabilities)
    scaled_top = count * Decimal(str(probabilities[choice]))
    scaled_expected = 1 + (count - 1) * Decimal(str(confidence))
    if abs(scaled_top - scaled_expected) > count * Decimal("0.01"):
        return fallback
    # A threshold can be low enough for a tie. Do not route by the provider's
    # choice of label when the reported probabilities give no unique winner.
    if sum(value == top for value in probabilities.values()) > 1:
        return {"queue": "human_review", "reason": "tied_top_probability"}
    if choice == "other":
        return {"queue": "human_review", "reason": "outside_supported_categories"}
    if confidence < threshold:
        return {"queue": "human_review", "reason": "below_example_threshold"}
    return {"queue": choice, "reason": "proposed_only_not_executed"}


class NoRedirect(request.HTTPRedirectHandler):
    """Do not forward an API credential through an unexpected HTTP redirect."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def unique_members(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """Do not let JSON member order decide which answer the router consumes."""
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Ambiguous JSON object: repeated member name.")
    return result


def reject_non_json_number(token: str) -> None:
    # The default decoder accepts these JavaScript constants, even in unused fields.
    raise ValueError(f"Invalid JSON number: {token}")


def call_api(payload: dict[str, Any], api_key: str, timeout: float = 20) -> dict[str, Any]:
    if not api_key.strip() or "\n" in api_key or "\r" in api_key:
        raise ValueError("Set a valid TYPESAFE_API_KEY in the environment.")
    if type(timeout) not in (int, float) or not math.isfinite(timeout) or timeout <= 0:
        raise ValueError("Timeout must be positive and finite.")
    req = request.Request(
        ENDPOINT, data=json.dumps(payload).encode("utf-8"), method="POST",
        headers={"Authorization": "Bearer " + api_key, "Content-Type": "application/json"},
    )
    # One bounded call, no hidden retries or automatic additional spend.
    with request.build_opener(NoRedirect()).open(req, timeout=timeout) as res:
        # An accepted job or partial representation is not a final classification,
        # even if its body already contains a plausible department Choice.
        if res.status in (202, 206):
            raise error.HTTPError(req.full_url, res.status, res.reason, res.headers, None)
        declared = res.getheader("Content-Length")
        transfer = res.getheader("Transfer-Encoding")
        # The stdlib only decodes a single chunked transfer coding. Other
        # codings, contradictory framing and HTTP/1.0 transfer headers must
        # not turn an undecoded body into a successful classification.
        if transfer is not None and (declared is not None or transfer.lower() != "chunked"
                                     or not res.chunked or res.version != 11):
            raise HTTPException("Unsupported or ambiguous response framing.")
        raw = res.read(1_000_001)
        if len(raw) > 1_000_000:
            raise ValueError("Response exceeds the tutorial's size limit.")
        # HTTPResponse.read(n) can return a short, syntactically valid JSON body
        # without raising IncompleteRead. Only compare lengths for fixed framing.
        if declared is not None:
            if any(int(size) != len(raw) for size in declared.split(",")):
                raise HTTPException("Incomplete fixed-length response.")
    result = json.loads(raw, object_pairs_hook=unique_members, parse_constant=reject_non_json_number)
    if not isinstance(result, dict):
        raise ValueError("Expected a JSON object from the API.")
    return result


class ReportOutputError(Exception):
    """The report was ready, but the output stream did not accept it."""


def print_report(report: dict[str, Any]) -> None:
    # Python sets stdout to None when no output descriptor was inherited.
    # print() would silently discard the report and let the CLI exit 0.
    if sys.stdout is None:
        raise ReportOutputError
    text = json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False)
    # Check before writing: a replacement-mode stream can silently corrupt
    # data instead of raising. Keep directly readable text when it fits.
    encoding = getattr(sys.stdout, "encoding", None)
    if encoding and not text.isascii():
        try:
            # Some legacy codecs encode different characters to the same bytes.
            lossless = text.encode(encoding).decode(encoding) == text
        except UnicodeError:
            lossless = False
        if not lossless:
            text = json.dumps(report, indent=2, allow_nan=False)
    try:
        print(text, flush=True)
    except (OSError, ValueError) as exc:  # Closed text streams raise ValueError.
        raise ReportOutputError from exc


def parse_threshold(text: str) -> float:
    """Return the smallest reportable confidence that meets the supplied cutoff."""
    try:
        rounded = float(text)  # Also retain the CLI's existing numeric syntax.
        exact = Decimal(text)
    except (ValueError, InvalidOperation):
        raise argparse.ArgumentTypeError("threshold must be a number from 0 to 1") from None
    if not exact.is_finite() or not 0 <= exact <= 1:
        raise argparse.ArgumentTypeError("threshold must be finite and between 0 and 1")
    # Reported confidences are floats rendered as their shortest decimal form.
    # Never lower a caller's minimum when mapping it onto that discrete set.
    return math.nextafter(rounded, math.inf) if Decimal(str(rounded)) < exact else rounded


def main(argv: list[str] | None = None) -> int:
    # argparse on Python 3.14 probes stdout for color support while creating
    # its help formatter; a closed stream can fail before parsing even begins.
    if sys.stdout is None or getattr(sys.stdout, "closed", False):
        print(json.dumps({"queue": "human_review", "reason": "output_error"}), file=sys.stderr)
        return 2
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--live", action="store_true", help="Opt in to one potentially billable API call")
    parser.add_argument("--ticket", help="Synthetic/non-sensitive ticket; live mode only")
    parser.add_argument("--model", help="Live mode only: model to request (default: jev-latest)")
    parser.add_argument("--threshold", type=parse_threshold, default=0.65, help="Illustrative only, NOT a calibrated accuracy guarantee")
    args = parser.parse_args(argv)
    if args.ticket is not None and not args.live:
        parser.error("--ticket requires --live; demo mode uses one fixed synthetic fixture")
    if args.model is not None and not args.live:
        parser.error("--model requires --live; the demo fixture is independent of any model")
    try:
        payload = make_payload(args.ticket if args.ticket is not None else SAMPLE,
                               args.model if args.model is not None else "jev-latest")
        response = call_api(payload, os.environ.get("TYPESAFE_API_KEY", "")) if args.live else DEMO
        proposal = propose_queue(response, args.threshold)
        invalid_response = proposal["reason"] == "invalid_response"
        print_report({
            "mode": "live_api" if args.live else "demo_fixture_not_a_model_result",
            "requested_model": payload["model"] if args.live else None,
            "threshold": args.threshold,
            "answers": None if invalid_response else response["answers"],
            "proposal": proposal,
        })
        return 2 if invalid_response else 0
    except ReportOutputError:
        # Buffered stdout may still contain the failed write. In a standalone
        # process, do not retry it at interpreter shutdown and mask exit code 2.
        if __name__ == "__main__" and sys.stdout is sys.__stdout__:
            sys.stdout = None
        reason = "output_error"
    except error.HTTPError as exc:
        exc.close()
        reason = f"http_{exc.code}"
    except (error.URLError, TimeoutError, OSError, HTTPException):
        reason = "network_or_timeout"
    except (ValueError, UnicodeError, RecursionError):
        # Deeply nested provider JSON can exceed decoder or report encoder limits.
        reason = "configuration_or_response_error"
    # Do not print credentials, request headers, ticket text or provider error bodies.
    print(json.dumps({"queue": "human_review", "reason": reason}), file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
