---
paths:
  - "host/maipai_body/settings_*.py"
  - "host/maipai_body/unit_settings.py"
  - "host/maipai_body/i18n*.py"
---
# Settings keys and pages
Adding a key touches, in order: `settings_keys.py` (or a plain key name), the `apply_settings` handler and state payload in `app.py`, a row in `settings_ui_p_<page>.py`, words in an `i18n_<area>.py` catalog for every language and registered in `i18n.py`, and a test. Full steps: `docs/design/recipes.md`, "Add a settings key".
- Web routes are `SettingsBackend.route_get` and `route_post` in `settings_page.py`. Every error says what went wrong and what to do.
- Check: `bash scripts/test-fast.sh -k settings` and `python3 scripts/i18n-gaps.py`.
