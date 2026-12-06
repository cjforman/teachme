"""The app's launcher (SPEC section 5): the Streamlit page in app.py, and one more address,
`/source/<n>`, that sends source file number n of the unit to the browser.

streamlit run teachme/serve.py -- --unit <unit_dir>     (fallback: env TEACHME_UNIT)

Only the files that the unit's unit.toml names as sources can be fetched, and only by their
number in that list.
"""

import mimetypes
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import streamlit as st  # noqa: E402

from teachme import store  # noqa: E402

SHOWN_AS_TEXT = {".md", ".txt", ".tex", ".bib", ".rst", ".py", ".toml", ".json", ".csv", ".yaml", ".yml"}
SHOWN_IN_THE_BROWSER = {"application/pdf", "image/png", "image/jpeg", "image/gif", "image/webp"}


async def source(request):
    from starlette.responses import FileResponse, PlainTextResponse

    unit, n = store.unit_arg(), request.path_params["n"]
    found = store.sources(store.load_unit(unit)) if store.is_unit(unit) else []
    file = found[n].get("file") if n < len(found) else None
    if file is None:
        return PlainTextResponse("This unit has no source file with that number.", status_code=404)
    kind = mimetypes.guess_type(file.name)[0] or "application/octet-stream"
    if file.suffix.lower() in SHOWN_AS_TEXT:
        kind = "text/plain"
    # Anything else (a web page, a document) is downloaded, not run in the app's own address.
    shown = kind == "text/plain" or kind in SHOWN_IN_THE_BROWSER
    return FileResponse(file, media_type=kind, filename=file.name,
                        content_disposition_type="inline" if shown else "attachment")


if hasattr(st, "App"):
    from starlette.routing import Route

    os.environ["TEACHME_SOURCE_LINKS"] = "1"  # tells app.py that /source/<n> answers
    app = st.App(Path(__file__).with_name("app.py"), routes=[Route("/source/{n:int}", source)])
else:  # an older Streamlit runs this file as an ordinary page
    st.error("teachme needs a newer Streamlit, one that has `st.App`. "
             "Run `python -m pip install --upgrade streamlit`, then start the app again.")
    st.stop()
