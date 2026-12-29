"""Explicit one-request Gemini verification with a credential-free report."""
import argparse
import getpass
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.ai import AIUnavailable, gemini_summary


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--live', action='store_true', help='Authorize one synthetic request to Google')
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    if not args.live:
        parser.error('Use --live to authorize one potentially billable request.')
    if not os.environ.get('GEMINI_MODEL'):
        parser.error('Set GEMINI_MODEL to a model ID first.')
    if not os.environ.get('GEMINI_API_KEY'):
        os.environ['GEMINI_API_KEY'] = getpass.getpass('Gemini API key (hidden): ')
    try:
        result = gemini_summary({'category': 'refund',
                                 'message': 'Synthetic customer requests a duplicate payment review.'})
        report = {'provider': 'gemini', 'success': True, 'schema_validated': True,
                  'category': result.category}
    except AIUnavailable as error:
        code = str(error)
        safe_code = code if re.fullmatch(r'gemini_http_[1-5][0-9]{2}', code) else 'gemini_configuration_or_response_error'
        report = {'provider': 'gemini', 'success': False, 'error_code': safe_code}
    finally:
        os.environ.pop('GEMINI_API_KEY', None)
    rendered = json.dumps(report, indent=2)
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(rendered + '\n', encoding='utf-8')
    print(rendered)
    return 0 if report['success'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
