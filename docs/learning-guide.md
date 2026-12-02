# Learning Guide — Project 007

Implementation and automated verification are engineering evidence. Documentation review, a personal walkthrough and an independent change remain pending until the learner actually completes them.

## New concepts to focus on

* **Headers versus bodies:** HEAD provides status and response metadata. It cannot prove that an application page contains the expected content.
* **Health as a policy:** HTTP 302 is a successful HTTP exchange but is classified as a redirect rather than healthy. Transport success and application health are different measurements.
* **Monotonic time:** elapsed duration should not depend on the wall clock moving forward or backward. A separate UTC clock gives a useful event timestamp.
* **Failure boundaries:** a failed endpoint becomes a result so independent endpoints still run. Invalid batch input is rejected before any endpoint runs.
* **Safe observability:** an error report should help an operator without repeating sensitive query strings, redirect targets or arbitrary exception text.
* **Finite timeout versus deadline:** a socket timeout applies to network operations and does not guarantee an entire check completes in that duration.

## Recommended reading order

1. `validation.py`: follow a URL from raw input to request URL and redacted display URL. Explain why all endpoints are validated first.
2. `monitor.py`: read `Result`, classification functions, `NoRedirects`, then `_check`. Locate the exact timer boundaries and closure path.
3. `reporting.py`: see how a single set of result records feeds both formats and the aggregate counts.
4. `cli.py`: trace input errors, operational outcomes and their exit codes.
5. `tests/test_monitor.py`: compare mocked transport tests with the real loopback server test.
6. `scripts/verify_wheel.py`: explain how an installed wheel is verified from a working directory outside the source checkout.

Run the synthetic demonstration with `python scripts/demo.py --output .qa/my-demo.txt` after installing the project. Read the transcript and compare its exit codes with the source. Do not use arbitrary third-party endpoints for practice.

## Prediction exercises

Write a prediction before running a focused test or local fixture:

1. What classification and exit code result from one 200 and one 302? Will the redirect target receive a request?
2. What happens when the first URL is valid and the second URL embeds a password? Does the first endpoint receive a request?
3. A server rejects HEAD with 405 but supports GET. How does this tool behave, and why?
4. What appears in JSON for `https://example.com/health?api_key=synthetic`? Which URL does the transport receive?
5. If wall time moves backward by an hour while monotonic time increases by 0.2 seconds, what should the latency be?
6. What happens when an endpoint times out and a later endpoint is healthy? Which aggregate counts increase?

## Debugging exercises

Use only the synthetic test fixtures, and keep your changes in a disposable branch or scratch copy.

* Temporarily replace the monotonic measurement with UTC subtraction. Write a deterministic test demonstrating why a changing wall clock is unsuitable.
* Temporarily call `response.read()` in `_check`. Find the test that immediately fails and explain why the fixture is more reliable than downloading a large body to prove the policy.
* Temporarily remove `NoRedirects`. Use the local redirect fixture to detect the unintended target request. Restore the handler.
* Introduce a direct `str(error)` diagnostic. Confirm that the synthetic secret-leak assertion fails, then restore the safe fixed message.
* Add an invalid second URL to a valid batch and trace why no network requests occur.

Do not publish the deliberately broken variants as working features.

## Interview questions

1. Why can `HTTPError` carry a useful response rather than merely a transport failure?
2. How does HEAD differ from GET, and what can a HEAD health check fail to discover?
3. Why use monotonic time for duration and UTC for event timestamps?
4. Why does a socket timeout not establish a whole-request deadline?
5. Why should URL validation happen for the entire batch before the first request?
6. What are the tradeoffs of refusing redirects and disabling environment proxies?
7. How does dependency injection improve determinism without replacing the real local-server test?
8. Which privacy risks remain after query redaction?
9. Why do the same reports count duplicate explicitly supplied URLs separately?

## Reserved independent challenge — `--max-latency-ms`

Add an optional positive finite latency threshold and a separate `slow` health classification. Do not silently change the current behavior when the flag is omitted.

Acceptance criteria:

* Define which successful HTTP responses can become slow and preserve redirect, unhealthy and network-failure distinctions.
* Validate the threshold and specify exact boundary behavior.
* Use the existing monotonic measurement; do not add sleeps, retries or another request.
* Add the classification to text, JSON, aggregate counts and exit-code policy.
* Add focused injected-clock tests for below, equal-to and above the threshold and for interaction with non-2xx outcomes.
* Update the documentation and demonstrate the behavior using an owned synthetic fixture.

This flag is intentionally absent from the initial release. Record personal documentation review, walkthrough and independent-change evidence only after doing the work.
