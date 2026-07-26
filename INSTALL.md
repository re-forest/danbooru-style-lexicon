# Hermes installation

This release directory is both the Hermes Plugin and the single source of its
`expand-krea2-style` Skill.

1. Put the extracted `danbooru-style-lexicon` directory under
   `~/.hermes/plugins/`.
2. Add `danbooru-style-lexicon` to `plugins.enabled`.
3. Add the Plugin's `skills` directory to `skills.external_dirs` so the same
   Skill source participates in Hermes's automatic skill index:

   ```yaml
   plugins:
     enabled:
       - danbooru-style-lexicon

   skills:
     external_dirs:
       - ~/.hermes/plugins/danbooru-style-lexicon/skills
   ```

4. Restart Hermes.

The external Skill path is not a second copy. Plugin registration exposes the
same file as `danbooru-style-lexicon:expand-krea2-style` for explicit loading,
while `external_dirs` exposes it as `expand-krea2-style` for automatic
selection.

The release contains a fixed lexicon checkpoint and has no hot reload. Replace
the whole Plugin directory with a newly verified release and restart Hermes to
refresh it.
