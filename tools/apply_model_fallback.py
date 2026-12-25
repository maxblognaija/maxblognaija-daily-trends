#!/usr/bin/env python3
"""Apply the model-fallback patch to main.py if it is not already present.

Run before ``python main.py`` in CI so that even a remote main.py without the
fallback gets the fix at run time.
"""
import pathlib
import sys

path = pathlib.Path("main.py")
source = path.read_text()

old = '''    model_id = urllib.parse.quote(model, safe="-._")
    url = f"{GEMINI_API}/{model_id}:generateContent"
    errors: list[str] = []
    for _attempt in range(2):
        data = request_json(url, method="POST", headers={"x-goog-api-key": api_key}, payload=payload, timeout=180)
        try:
            raw_text = extract_gemini_text(data)
            return parse_article(raw_text, today=today, sources=news, site_name=site_name,
                                 extra_labels=extra_labels)
        except GenerationError as exc:
            errors.append(str(exc))
    raise GenerationError("; ".join(errors))'''

new = '''    # A bad GEMINI_MODEL value (for example gemini-3.8-flash) returns HTTP 404 from
    # the Gemini API and would stop every post. Fall back to the known-good default model.
    models_to_try = [model]
    if model.strip().casefold() != DEFAULT_MODEL.casefold():
        models_to_try.append(DEFAULT_MODEL)
    errors: list[str] = []
    for index, current_model in enumerate(models_to_try):
        model_id = urllib.parse.quote(current_model, safe="-._")
        url = f"{GEMINI_API}/{model_id}:generateContent"
        not_found = False
        for _attempt in range(2):
            try:
                data = request_json(url, method="POST", headers={"x-goog-api-key": api_key}, payload=payload, timeout=180)
            except HttpError as exc:
                if exc.status == 404 and index + 1 < len(models_to_try):
                    log(f"WARNING: Model '{current_model}' returned HTTP 404; falling back to '{DEFAULT_MODEL}'.")
                    errors.append(f"{current_model}: HTTP 404 (model not found)")
                    not_found = True
                    break
                raise
            try:
                raw_text = extract_gemini_text(data)
                return parse_article(raw_text, today=today, sources=news, site_name=site_name,
                                     extra_labels=extra_labels)
            except GenerationError as exc:
                errors.append(str(exc))
        if not_found:
            continue
        break
    raise GenerationError("; ".join(errors) or "No article generated")'''

if "models_to_try" in source:
    print("Fallback already present; nothing to do.")
    sys.exit(0)
if old not in source:
    print("WARNING: expected block not found; skipping patch.")
    sys.exit(0)
path.write_text(source.replace(old, new, 1))
print("Applied model fallback patch to main.py.")
