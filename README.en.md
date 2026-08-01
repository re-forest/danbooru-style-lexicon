# danbooru-style-lexicon

[繁體中文（台灣）](README.zh-TW.md)

A Danbooru-derived visual-style lexicon and Hermes plugin for expanding simple
style requests into English prompt segments suitable for a Krea2 Turbo
workflow.

## What it provides

- A fixed lexicon snapshot with 568 records: 250 emittable, 318 blocked, and
  44 core entries.
- `style_lexicon_search` for retrieving relevant style candidates.
- `style_lexicon_get` for reading selected records by stable ID.
- The `expand-krea2-style` skill, which guides Hermes in using the lexicon as
  supplemental knowledge rather than as a complete prompt generator.

The intended flow is:

1. The user gives Hermes a simple style description in natural language.
2. Hermes translates or interprets it as English retrieval concepts.
3. The plugin returns relevant lexicon fragments.
4. Hermes selects useful fragments and may supplement them with ordinary
   English when the lexicon does not cover the request.
5. Hermes produces an English prompt or style segment for the next ComfyUI
   Krea2 Turbo workflow stage.

## Scope and limitations

- This is not a complete Danbooru tag database.
- Only records with `krea2_emit: true` may be emitted as lexicon-derived prompt
  fragments.
- Blocked records are non-emittable lexicon records; their concepts are not
  forbidden from ordinary natural-language expression by Hermes.
- The lexicon content is an LLM-assisted draft and has not been manually
  polished entry by entry.
- The plugin is designed for Hermes and Krea2 Turbo-oriented workflows. It does
  not claim identical behavior across every LLM or image model.
- This project is independent and is not affiliated with Danbooru.

## Installation

See [INSTALL.md](INSTALL.md) for the Hermes plugin and skill installation
instructions.

## Development

Run the deterministic test suite:

```powershell
python -m unittest discover -s tests -v
```

Validate the lexicon and inspect retrieval behavior:

```powershell
python scripts/validate_lexicon.py
python scripts/probe_retrieval.py
```

Build the distributable plugin archive:

```powershell
python scripts/build_release.py
```

## Data provenance and licensing

The lexicon was derived from the public
[`CheNing233/datasets_danbooru_tag_wiki`](https://huggingface.co/datasets/CheNing233/datasets_danbooru_tag_wiki)
dataset and transformed for this retrieval and prompt-expansion use case.

Project code and original documentation are released under the MIT License.
Source-derived wiki text remains subject to the terms and attribution
requirements of its original contributors and source.
