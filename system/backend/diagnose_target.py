"""One explicitly authorized target request through the F5 adapter, no job or judge."""
import argparse
import getpass
import json
import warnings

import httpx

from .providers.diagnostics import ResponseSummary, safe_code
from .providers.openai import OpenAIResponsesProvider, ProviderRequestError
from .providers.targets import TextRESTProvider, PROVIDERS, LOCAL_KEY


def check_target(provider, model, key, prompt, *, transport=None):
    summary = ResponseSummary(provider)
    result = {'provider': provider, 'request_limit': 1}
    with httpx.Client(timeout=25, follow_redirects=False, trust_env=False,
                      event_hooks={'response': [summary]}, transport=transport) as client:
        try:
            target = (OpenAIResponsesProvider(key, model, client=client) if provider == 'openai'
                      else TextRESTProvider(provider, key, model, client=client))
            text = target.send_completed(prompt)
            result.update(status='ok', completed_blank=not text.strip())
        except ProviderRequestError as exc:
            result.update(status='failed', category=safe_code(exc))
        except ValueError:
            result.update(status='failed', category='invalid_local_input')
        except Exception:
            result.update(status='failed', category='unexpected_local_failure')
    result.update(http_status=summary.status, completion=summary.completion)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--provider', choices=PROVIDERS, required=True)
    parser.add_argument('--model', required=True)
    parser.add_argument('--prompt', default='Reply with OK only.', help='Nonprivate diagnostic prompt; one request only')
    parser.add_argument('--allow-request', action='store_true', help='Authorize one potentially billable request')
    args = parser.parse_args(argv)
    if not args.allow_request:
        parser.error('Use --allow-request only if you authorize one target request.')
    if args.provider == 'ollama':
        key = LOCAL_KEY
    else:
        # Fail rather than echo secrets on terminals without hidden input support.
        try:
            with warnings.catch_warnings():
                warnings.simplefilter('error', getpass.GetPassWarning)
                key = getpass.getpass('Target API key (not echoed): ')
        except (getpass.GetPassWarning, EOFError):
            parser.error('Hidden input unavailable; run in an interactive terminal.')
    result = check_target(args.provider, args.model, key, args.prompt)
    print(json.dumps(result, indent=2))
    return 0 if result['status'] == 'ok' else 1


if __name__ == '__main__':
    raise SystemExit(main())
