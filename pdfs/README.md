# PDFs

Drop PDF files of literature here to read them inside the web interface.

## Naming convention

Use the literature `id` as the filename. Examples:

- `sontag-1977-on-photography.pdf`
- `barthes-1980-camera-lucida.pdf`
- `arbus-2003-revelations.pdf`

(The id is the slug shown for each entry — same one used as the JSON key.)

## Linking a PDF to a literature entry

After dropping a file here, ask Claude to wire it up:

- "Wire up the Sontag PDF"
- "Add the camera-lucida PDF"
- "Link the new Szarkowski PDF I just dropped in"

Claude will set the `pdf_path` field on the matching `literature` entry in `data/literature.json` and regenerate `index.html` so the **View PDF** button appears on that row.

## Path conventions

Two forms work:

- **Local path** relative to `index.html`: `pdfs/sontag-1977-on-photography.pdf`
- **External URL**: any direct link to a PDF, e.g. `https://example.org/papers/szarkowski.pdf`

Both render in the in-page viewer.

## Notes

- The viewer uses your browser's built-in PDF rendering (Chrome, Firefox, Safari, Edge).
- If a PDF refuses to render in the embedded iframe (rare, usually a CSP issue with external URLs), use the **Open in new tab** link in the viewer header.
- For full-text search across PDFs (module 3), Claude can also extract a `.txt` of each PDF and store its path in `full_text_path` — ask when you want that turned on.
