"""OpenAI-compatible schemas exposed to Hermes."""

SEARCH_TOOL_NAME = "style_lexicon_search"
GET_TOOL_NAME = "style_lexicon_get"
TOOLSET_NAME = "style_lexicon"

SEARCH_SCHEMA = {
    "name": SEARCH_TOOL_NAME,
    "description": (
        "Search the English Krea2 Turbo style lexicon for optional visual "
        "language evidence. Supply concise English concepts prepared from "
        "the user's request. The Tool returns candidates, unmatched terms, "
        "blocked direct matches, and contrast signals; it does not write "
        "the final prompt. For prompt-expansion behavior, load the bundled "
        "skill danbooru-style-lexicon:expand-krea2-style."
    ),
    "parameters": {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "search_terms": {
                "type": "array",
                "description": (
                    "One to eight unique English visual concepts. Search "
                    "each concept independently; do not pass the original "
                    "Chinese request."
                ),
                "minItems": 1,
                "maxItems": 8,
                "uniqueItems": True,
                "items": {"type": "string", "minLength": 1},
            },
            "preferred_slots": {
                "type": "array",
                "description": (
                    "Optional soft ordering hints. They never filter or "
                    "create candidates."
                ),
                "uniqueItems": True,
                "items": {
                    "type": "string",
                    "enum": ["style", "scene", "camera", "either"],
                },
                "default": [],
            },
            "preferred_axes": {
                "type": "array",
                "description": (
                    "Optional known-axis soft ordering hints. Omit rather "
                    "than guess."
                ),
                "uniqueItems": True,
                "items": {
                    "type": "string",
                    "enum": [
                        "aesthetic",
                        "background",
                        "camera",
                        "color",
                        "format",
                        "light",
                        "line",
                        "medium",
                        "other_visual",
                        "print_texture",
                        "shading",
                    ],
                },
                "default": [],
            },
            "limit": {
                "type": "integer",
                "description": (
                    "Maximum candidates. Must be at least the number of "
                    "search_terms so every matched term can be represented."
                ),
                "minimum": 1,
                "maximum": 12,
                "default": 8,
            },
        },
        "required": ["search_terms"],
    },
}

GET_SCHEMA = {
    "name": GET_TOOL_NAME,
    "description": (
        "Retrieve complete factual lexicon data for one to twelve exact IDs "
        "returned by style_lexicon_search. Use when compact candidates need "
        "clarification, relationship context, or blocked-entry inspection. "
        "This Tool does not compare concepts or compose prompts. Follow the "
        "bundled skill danbooru-style-lexicon:expand-krea2-style."
    ),
    "parameters": {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "ids": {
                "type": "array",
                "description": "One to twelve unique, exact lexicon IDs.",
                "minItems": 1,
                "maxItems": 12,
                "uniqueItems": True,
                "items": {"type": "string", "minLength": 1},
            }
        },
        "required": ["ids"],
    },
}
