# Choosing a layout in the medsci slide template

The template is `templates/slide_template/` (README there: placeholders, colours, starters). This
page answers one question per slide: which layout? The rules for what goes on a slide (assertion
titles, type floor, empty space) are in `presentation_design_guidelines.md` §1–3 and are not
repeated here.

## Pick by what the slide has to do

| The slide has to... | Layout |
|---|---|
| say who is speaking, where | Cover |
| declare conflicts and funding | Disclosure |
| show the route through a talk of more than three parts | Agenda (research) or Table (lecture roadmap) |
| make one number the thing people leave with | Key Finding — once per talk |
| make the design believable | Study Design: the flow diagram, drawn as code, plus three facts |
| show the evidence for the title | Result · Figure (one figure) or Result · Table (a few rows) |
| set two things against each other | Comparison — only when the contrast is the argument |
| name why the finding might be wrong | Limitations: three, each with its effect on the result |
| leave three lines the room can repeat | Take-home |
| open a part of a lecture | Section |
| teach from an image | an Imaging layout: Case, 2×2, 1×3, DSA Pair, 4 Steps, Full, Full Center |
| check that a taught point landed | Imaging · Quiz; make the answer appear on click (the starters do; on a slide you add, Animations > Appear) |
| tell a case that went wrong and what changed | Lessons |
| summarise a part as a table the handout will repeat | Table, or Imaging · Overlay Table over a dimmed image |
| end | Closing: the conclusion in one line and a contact line, never a bare "thank you" |
| anything else | Content or Title Only, before inventing a new arrangement |

If two layouts fit, the slide is probably carrying two messages. Split it.

## The research-talk set

Disclosure, Agenda, Key Finding, Study Design, Result · Figure, Result · Table, Comparison,
Limitations, Take-home and References · QR are the slides a conference oral or a journal club is
built from. `new_deck.py --type conference-oral` and `journal-club` each use a subset, in the order
listed in the template README's starter table. They share three choices:

- **No section name and no band, unless the speaker asked for the band.** By default a short talk
  names no sections. With `--band` these layouts carry a section name too: use the part of the
  talk (Background, Methods, Results, Limits, Summary), never the slide's own title. Where the
  band would only repeat the title (Disclosures; a backup slide whose title starts "Backup"),
  delete the section-name box on that slide or change the title, so the word is said once.
- **No line under the title.** The title already states the point; where to look is said aloud.
  Result · Table keeps one line under the table, naming the row to read.
- **The template spends the first accent once**, on the Key Finding number. A deck with Key
  Finding on four slides has no key finding. The two accents are otherwise the speaker's, on a
  phrase, not a whole line (`presentation_design_guidelines.md` §4).

Not every talk needs every one. Agenda belongs in a talk of more than three parts; Comparison only
when a contrast carries the claim; References · QR goes after the last slide, off the clock. After
a Thank you or Questions slide that is automatic. After the template's end slide (no "thank you"),
pass the References slide number to `check_deck_budget.py --backup-from`.

## Three choices that are easy to get wrong

- **Black is for radiological images.** The Imaging layouts are black because CT, MR, angiography
  and ultrasound are read on black. A diagram, a chart, a photograph of a document or a figure
  from a paper with a white ground goes on a white layout: on black it becomes a white rectangle
  and the slide reads as a mistake.
- **The cover carries no content figure.** Title, presenter, affiliation, meeting. The optional
  picture slot is for an institution's own cover picture; a result panel on the cover is seen
  before anyone knows what it shows.
- **Plain or banded is the speaker's call.** The default has no band. `new_deck.py --band` puts
  the section name in a slim band across the top (template README). Choose once for the deck.

## Teaching decks

For a lecture, the order that works is: one case that shows why the topic matters, the roadmap
table, then for each part the same fixed sequence (definition, who, imaging, differential), images
large with labels on the anatomy, a summary table at the end of the part, and a quiz per taught
item. The image comes first and the words appear on click, because the audience reads whatever is
on the screen before it looks at the image. Keep the sequence labels and their order fixed through
the deck. Paste the summary tables into the handout (`medsci_handout.docx`), which also carries the
sentences the slides left out, so the slides can stay sparse.

What the lectures that hold a room have in common, beyond that order:

- In the first two or three minutes, give one frame the rest hangs on (a decision, a map of the
  anatomy, a classification), and return to it by name on later slides.
- One colour means one thing through the deck: the colour of a term in the text is the colour of
  its arrow or outline on the image.
- Say what must be remembered and what can be looked up; where no accepted criterion exists, say
  so.
- A case that went wrong, with what changed afterwards, teaches more than a third typical one.
- End each part on its summary table and the deck on three lines; rehearse against the clock.

Use the speaker's own de-identified cases where possible; a lecture built only from journal
figures is one the audience could have read. De-identify the image file before inserting it (pixels
and metadata): a crop or a shape in PowerPoint hides a field on screen and leaves it in the file.
