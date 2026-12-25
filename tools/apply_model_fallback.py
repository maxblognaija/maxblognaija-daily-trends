"""Apply the model-fallback patch to main.py if it is not already present.

Run before ``python main.py`` in CI so that even a remote main.py without the
fallback gets the fix at run time.
"""
import pathlib
import sys

path = pathlib.Path("main.py")
source = path.read_text()

MARKER = "Model fallback chain"

ORIGINAL_BLOCK = '''    model_id = urllib.parse.quote(model, safe="-._")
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

OLD_FALLBACK_BLOCK = '''    # A bad GEMINI_MODEL value (for example gemini-3.8-flash) returns HTTP 404 from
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

NEW_BLOCK = '''    # Model fallback chain: try the configured model, then known-good models, so the
    # run succeeds no matter which model (3.6 or 3.8, or any other) is configured.
    candidate_models = [model.strip() or DEFAULT_MODEL]
    for fallback in FALLBACK_MODELS:
        if fallback.strip().casefold() not in {m.casefold() for m in candidate_models}:
            candidate_models.append(fallback.strip() or DEFAULT_MODEL)
    errors: list[str] = []
    for index, current_model in enumerate(candidate_models):
        model_id = urllib.parse.quote(current_model, safe="-._")
        url = f"{GEMINI_API}/{model_id}:generateContent"
        not_found = False
        for _attempt in range(2):
            try:
                data = request_json(url, method="POST", headers={"x-goog-api-key": api_key}, payload=payload, timeout=180)
            except HttpError as exc:
                if exc.status == 404 and index + 1 < len(candidate_models):
                    next_model = candidate_models[index + 1]
                    log(f"WARNING: Model '{current_model}' returned HTTP 404; falling back to '{next_model}'.")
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

changed = False

# Add FALLBACK_MODELS constant if missing.
if "FALLBACK_MODELS" not in source:
    source = source.replace(
        'DEFAULT_MODEL = "gemini-3.6-flash"\n',
        'DEFAULT_MODEL = "gemini-3.6-flash"\nFALLBACK_MODELS = ("gemini-3.6-flash", "gemini-3.8-flash")\n',
        1,
    )
    changed = True

if MARKER in source:
    # New version already present; nothing more to do for the block.
    if changed:
        path.write_text(source)
        print("Applied FALLBACK_MODELS constant to main.py.")
    else:
        print("Fallback already present; nothing to do.")
    sys.exit(0)

if ORIGINAL_BLOCK in source:
    source = source.replace(ORIGINAL_BLOCK, NEW_BLOCK, 1)
    changed = True
elif OLD_FALLBACK_BLOCK in source:
    source = source.replace(OLD_FALLBACK_BLOCK, NEW_BLOCK, 1)
    changed = True
else:
    print("WARNING: expected block not found; skipping patch.")
    if changed:
        path.write_text(source)
    sys.exit(0)

path.write_text(source)
print("Applied model fallback patch to main.py.")