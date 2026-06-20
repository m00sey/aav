# Diagrams

GLEIF-branded renders of the proposal diagrams. The `.mmd` files are the source;
the `.svg`/`.png` are generated. Brand colours come from
`/Users/m00sey/dev/gleif-brand/gleif-tokens.css` (cyprus root, green vLEI
credentials, mauve dossier, azure wrappers, honey documents).

## Re-render

```bash
npx -y -p @mermaid-js/mermaid-cli mmdc \
  -i dossier-graph.mmd -o dossier-graph.svg \
  -c mermaid-config.json --cssFile theme.css -b white
# add `-s 2` and `-o dossier-graph.png` for a 2x PNG
```

The inline (un-themed) versions in `../implementation-guide.md` carry the
same GLEIF `classDef` colours so they render on-brand in hackmd/GitHub; the
`theme.css`/config above additionally fix edge-label contrast and fonts for the
exported assets.
