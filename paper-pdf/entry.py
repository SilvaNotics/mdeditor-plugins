"""Document-plugin protocol v1 entry point for Paper PDF."""

import json
from pathlib import Path
import sys

# The host invokes this file with Python -I. Only this plugin's own source
# directory is added; the working directory and PYTHONPATH stay excluded.
sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from mdeditor_paper_pdf.layout import html_document as html_document
from mdeditor_paper_pdf.markdown import markdown
from mdeditor_paper_pdf.pdf import fit_formulas as fit_formulas, launch_browser as launch_browser, preview, render_pdf
from mdeditor_paper_pdf.protocol import send


def main():
    try:
        request = json.loads(sys.stdin.readline())
        if request.get('apiVersion') != 1 or request.get('action') != 'export':
            raise ValueError('Unsupported paper-pdf request')
        operation = request['operation']
        if operation == 'prepare':
            result = {'defaults': markdown(request)[3]}
        elif operation == 'run':
            result = render_pdf(request)
        elif operation == 'preview':
            result = preview(request)
        else:
            raise ValueError('Unsupported paper-pdf operation')
        send('result', data=result)
    except ModuleNotFoundError as error:
        send('error', code='missing-dependency', message=f'Install the plugin requirements into its Python environment ({error.name}).')
    except Exception as error:
        send('error', code='paper-pdf-failed', message=str(error)[:1000])


if __name__ == '__main__':
    main()
