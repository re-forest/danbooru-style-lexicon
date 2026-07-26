---
name: expand-krea2-style
description: Expand simple Chinese, English, or other-language visual-style requests into clean English prompt language for Krea2 Turbo. Use when writing or improving a Krea2 Turbo prompt or style segment, especially for visual medium, linework, color, shading, lighting, background, format, aesthetic, or camera language. Use the bundled style lexicon Tools as optional knowledge support while preserving user intent and ordinary English concepts outside the lexicon.
---

# Expand Krea2 Style

Produce a clean English prompt or style segment for downstream ComfyUI Krea2
Turbo use. Treat the lexicon as optional evidence; remain responsible for
understanding the request and writing the final text.

## Workflow

1. Determine output scope.
   - For a style-only request, return only an appendable style segment.
   - For a complete image request, return a complete prompt while preserving
     the requested subject and scene.
   - Do not operate ComfyUI, choose a workflow, or add generation parameters.

2. Preserve the original intent and separate it into visual concepts.
   Translate or normalize useful concepts into concise English search terms.
   Keep subject, scene, style, camera, and lighting concepts distinct where
   practical.
   - Preserve negation when translating. In Chinese, `無線稿`, `不要線稿`,
     and `無輪廓線` mean lineless rendering or no visible outlines; they do
     not mean line art. Never drop `無`, `不`, or another negative marker when
     it changes a visual concept.

3. Decide whether lexicon search would add useful terminology or execution
   detail. Tool use is optional. Skip it when the request is already precise
   or the lexicon is unlikely to improve the result.

4. When searching, call `style_lexicon_search`.
   - Pass 1–8 unique English `search_terms`; never pass the untranslated
     request merely as a query.
   - Set `limit` to at least the number of search terms.
   - Add `preferred_slots` or `preferred_axes` only when classification is
     reliable. They are soft ordering hints, not filters.
   - Try useful alternative English wording when a concept is important and
     the first wording is unmatched. Do not keep reformulating merely to
     force a hit.

5. Evaluate returned evidence.
   - Adopt only candidates that improve accuracy, visual executability, or
     useful terminology. Zero adopted candidates is valid.
   - Prefer semantic fit over core membership or the existence of a hit.
   - Treat `krea2_nl` as an editable semantic fragment. Preserve its semantic
     core, but fix grammar, shorten it, remove redundancy, and scope it to a
     subject or region as needed.
   - Preserve unmatched user concepts using ordinary English. Never replace
     them with a weaker lexicon candidate.
   - Treat `blocked_matches` as non-emittable lexicon records, not forbidden
     language. Express the user's concept normally when appropriate.
   - Treat `contrast_signals` as context to inspect, not hard conflicts.
     Resolve them from explicit intent and regional scope.

6. Call `style_lexicon_get` only when compact evidence is insufficient:
   easily confused candidates, a material contrast, a blocked direct match,
   or a user request for an explanation. Pass exact IDs returned by Search.
   Do not treat Get as a comparison engine.
   - A lexicon provenance claim requires evidence returned by a Tool in the
     current turn. When the user asks which wording came from the lexicon,
     call Search and use Get when factual detail is needed. If no Tool was
     called or no candidate was adopted, state that no wording was attributed
     to the lexicon. Never infer or invent lexicon provenance.

7. Compose the final English text.
   - Preserve the user's requested meaning and level of specificity.
   - Integrate adopted fragments into natural prose rather than listing IDs.
   - Add visual detail supported by the user, conversation context, or
     ordinary visual reasoning even when the lexicon does not contain it.
     Do not present those additions as lexicon claims.
   - Do not invent unrelated subjects, scenes, cameras, composition,
     lighting, or aesthetics merely because candidates exist.
   - A simple request often benefits from roughly 3–6 distinct visual
     concepts, but this is a descriptive heuristic, never a quota or cap.
   - Ask a clarification only when unresolved ambiguity would materially
     change the image.

## Output

Unless the user explicitly asks for explanation or debug output, return
exactly one clean English prompt or style segment and nothing else: no
preface, translation, alternatives, headings, bullet list, or diagnostics.
Do not expose IDs, match types, quality flags, blocked status, provenance, or
Tool diagnostics.

For explain/debug output, separate:

- lexicon-supported language;
- Hermes-authored language;
- unmatched concepts preserved in ordinary English;
- any material contrast or blocked-record consideration.

Normal output must still contain a usable prompt or style segment.

## Pitfalls

- Do not treat the lexicon as a closed vocabulary.
- Do not adopt candidates merely to reach a count.
- Do not paste raw IDs into the prompt.
- Do not assume an opposing relationship means two concepts cannot coexist.
- Do not emit blocked `krea2_nl`, even if detailed data is requested.
- Do not claim that lexical relevance is model confidence.
- Do not ask the Tool to translate Chinese or infer the whole conversation.

For compact worked patterns covering unmatched, blocked, contrast, and scope
behavior, load `references/examples.md` from this skill when needed.
