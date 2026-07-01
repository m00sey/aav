# Diagrams

GLEIF-branded renders of the implementation-guide diagrams. The `.mmd` files are
the source; the `.svg`/`.png` are generated. Brand colours come from
`/Users/m00sey/dev/gleif-brand/gleif-tokens.css` (cyprus/turquoise core, spring
green, mauve, azure, honey accents).

| Asset | Source | Shows |
| --- | --- | --- |
| `dossier-graph.{svg,png}` | `dossier-graph.mmd` | the credential graph — GLEIF → QVI → LE → ECR, the Dossier binding wrappers + authority, each wrapper committing a document |
| `aav-workflow-swimlane.{svg,png}` | `aav-workflow-swimlane.mmd` | the end-to-end workflow swimlane — credential setup → prepare & sign → IPEX grant/admit → verify → verdict, across GLEIF / QVI / LOU / Authorized Representative lanes |

## Re-render

```bash
# flowchart (dossier graph)
npx -y -p @mermaid-js/mermaid-cli mmdc \
  -i dossier-graph.mmd -o dossier-graph.svg \
  -c mermaid-config.json --cssFile theme.css -b white
# swimlane (workflow) — same config/theme
npx -y -p @mermaid-js/mermaid-cli mmdc \
  -i aav-workflow-swimlane.mmd -o aav-workflow-swimlane.svg \
  -c mermaid-config.json --cssFile theme.css -b white
# add `-s 2` and `-o <name>.png` for a 2x PNG
```

`mermaid-config.json` carries both the flowchart and sequence-diagram theme
variables (GLEIF palette + Calibri); `theme.css` fixes edge-label contrast for the
flowchart export. The inline (un-themed) versions in `../implementation-guide.md`
render on-brand in hackmd/GitHub via their `classDef` colours.
