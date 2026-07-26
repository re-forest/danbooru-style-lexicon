# Worked Patterns

Use these as behavior patterns, not fixed wording.

## Simple Chinese style request

User: `柔和水彩質感，不要明顯線稿`

`無線稿`, `不要線稿`, and `無輪廓線` are negative concepts. Translate them
as `lineless rendering` or `no visible outlines`, never as `line art`.

Prepare:

```json
{
  "search_terms": ["watercolor medium", "lineless rendering"],
  "preferred_slots": ["style"],
  "preferred_axes": ["medium", "line"],
  "limit": 8
}
```

Possible style segment:

```text
soft traditional watercolor washes, lineless rendering with forms defined by paint and tonal value rather than prominent outlines
```

`soft` and the absence of prominent outlines come from the user's intent.
The adopted fragments remain editable.

## Unmatched concepts

User: `電影感邊緣光`

If `cinematic lighting` and `rim lighting` are unmatched, retain them:

```text
cinematic rim lighting tracing the subject's silhouette
```

Do not substitute lens flare, backlighting, or another weaker entry simply to
obtain a lexicon hit.

## Blocked direct match

User requests `cel shading`.

Search may report a blocked direct record and active candidates such as
`anime_coloring`. Adopt an active candidate only when its meaning fits.
Otherwise express `cel shading` in ordinary English. Blocked means that the
stored fragment is not approved for emission; it does not ban the concept.

## Contrast by scope

User: `角色是平塗動畫風，但背景要有筆觸感`

Flat color and painterly concepts may have a contrast signal. They can still
coexist because the request assigns them to different regions:

```text
hard-edged flat anime coloring on the character, set against a softly painterly brush-textured background
```

Do not discard either concept or ask for clarification when scope resolves
the contrast.

## Style-only versus complete prompt

For `幫我補一段復古印刷風格`, return only an appendable style segment.

For `畫一位雨中的偵探，復古印刷風格`, preserve the detective and rain while
integrating the style into a complete English prompt. Do not add an unrelated
camera angle, lighting scheme, or location.

## Explain mode

When asked why wording was chosen, provide the usable English result first,
then briefly identify:

- adopted lexicon concepts;
- ordinary Hermes additions;
- unmatched concepts retained without substitution;
- any contrast or blocked-record handling that affected the decision.
