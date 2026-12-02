"""Pick the most specific domain card for an identification result.

    exact version known  -> that model's full card                  (level "version")
    only the line known  -> line-level fields of its known models   (level "family"), if the line has at
                            least 2 known versions; otherwise the developer card (see below)
    only the developer   -> family-level fields of all its models   (level "developer")
    nothing known        -> no card                                 (level "none")

Why 2 versions: the version is Unknown because the chatbot did not fit any known version. If the line has
only one known version, that version did not fit, so nothing shows the chatbot is really in that line rather
than another line from the same developer (e.g. a new Claude Haiku judged "Claude Sonnet, version Unknown").
The developer card is the safe choice there.

Group cards (family/developer) only show fields marked `level: family` in cards/fields/*.yaml, and say which
model each value comes from. A value shared by every model in the group is marked `same_for_all`.

`models` describes the known model identities; build it from the system catalog with load_catalog().
`known` limits group cards to these model keys, e.g. the models the identifiers were trained on, so a card
never draws on a model the system has not seen. Pass it in production.

    from card_lookup import load_catalog, lookup_card
    models = load_catalog()
    lookup_card(models, version_key="llama3.1-8b")
    lookup_card(models, line="GPT Luna", known=[...])          # version Unknown
    lookup_card(models, developer="OpenAI", known=[...])       # line Unknown
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
from cardlib import DOMAINS, _domain_card, build_card, card_models, load_card, load_fields  # noqa: E402

CATALOG = HERE.parent / "system" / "catalog" / "models.json"
LEVELS = ["version", "family", "developer", "none"]
MIN_FAMILY_MODELS = 2      # known versions a line needs before its family card is used
_FAMILY_NAMES = {"gpt": "GPT"}   # catalog family_id -> display name when a model has no product_line


def load_catalog(path=CATALOG):
    """model_key -> {"line", "developer", "name"} from the system catalog.
    The line is the catalog's product_line (e.g. "GPT Luna"); models without one use their family
    (e.g. "Llama"), matching the harness's family names."""
    raw = json.loads(Path(path).read_text())["models"]
    return {k: {"line": v.get("product_line") or _FAMILY_NAMES.get(v["family_id"], v["family_id"].capitalize()),
                "developer": v["developer"], "name": v.get("display_name", k)}
            for k, v in raw.items()}


def _members(models, test, known):
    """Models that have cards, are in the catalog, pass the test, and are known."""
    return [k for k in card_models() if k in models and test(models[k]) and (known is None or k in known)]


def _same(a, b):
    return isinstance(a, str) and isinstance(b, str) and a.strip().lower() == b.strip().lower()


def _group_card(level, label, members, domains, why=""):
    out = {"level": level, "label": label, "model_key": None, "confirmed": False, "known_models": members,
           "note": f"{'Version' if level == 'family' else 'Family and version'} unknown{why}. Showing the fields "
                   f"that hold for every model in this {level}, taken from its known models: possible obligations, "
                   f"not confirmed for the deployed model.", "domains": []}
    for d in domains:
        spec, fields = load_fields(d), []
        for f in spec["fields"]:
            if f["level"] != "family" or f["filled_by"] in ("organization", "system"):
                continue
            values = []
            for k in members:
                entry = next(e for e in _domain_card(d, k)["fields"] if e["id"] == f["id"])
                if entry.get("missing"):
                    continue
                same = next((v for v in values if v["value"] == entry["value"]), None)
                if same:
                    same["from_models"].append(k)
                else:
                    values.append({"value": entry["value"], "source": entry.get("source"), "from_models": [k]})
            fields.append({"id": f["id"], "name": f["name"], "values": values,
                           "same_for_all": len(values) == 1 and len(values[0]["from_models"]) == len(members)})
        out["domains"].append({"domain": d, "title": spec["title"], "fields": fields})
    return out


def lookup_card(models, version_key=None, line=None, developer=None, known=None, domains=DOMAINS):
    """The most specific card available, as a dict with a `level` from LEVELS."""
    if (version_key and version_key in models and (known is None or version_key in known)
            and load_card(domains[0], version_key) is not None):
        card = build_card(version_key, domains=domains)
        return {"level": "version", "label": models[version_key]["name"], "known_models": [version_key], **card}
    why = ""
    if line and line != "Unknown":
        members = _members(models, lambda m: _same(m["line"], line), known)
        if len(members) >= MIN_FAMILY_MODELS:
            return _group_card("family", line, members, domains)
        if members:
            why = (f" (identified as {line}, but only one {line} version is known and it did not fit, "
                   f"so the line is not certain)")
        developer = developer or next((m["developer"] for m in models.values() if _same(m["line"], line)), None)
    if developer and developer != "Unknown":
        members = _members(models, lambda m: _same(m["developer"], developer), known)
        if members:
            label = next(m["developer"] for k, m in models.items() if k in members)
            return _group_card("developer", label, members, domains, why)
    return {"level": "none", "label": None, "model_key": None, "confirmed": False, "known_models": [],
            "note": "No developer, family or version identified, so no card can be attached.", "domains": []}
