# The marks an AI leaves on a deck — and how not to leave them

Read this **before drafting a single slide.** `check_slide_tells.py` catches these after the deck
exists. This file is so that the deck does not need catching.

---

## The thing being complained about is not ugliness

Reviewers now say roughly a third of the decks they receive were made by an AI, that they can spot
it instantly, and — this is the part that matters — that the tell is **not that the deck is ugly.**
Templates have solved ugly. The tell is that *the deck stops communicating* (the block quotes in
this file are translated from Korean):

> "Slides made with AI have a particular affectation about them, and because of it, what they are
> trying to say just does not come across. You can't really read what the person making them was
> thinking."

And the diagnosis behind it:

> "This doesn't come from wanting the message to reach the reader. It seems to be just for the
> convenience of the person making it, with one click."

That is the whole problem in one sentence. **A generated deck optimises the maker's comfort. A
presentation exists to serve the audience.** Every rule below follows from that, and any rule that
stops following from it should be deleted.

Investors are now telling their portfolio founders never to use AI for an IR deck. Not because it
looks bad — because it reads as *someone who has not thought about this yet*.

---

## 1. Scaffolding shipped with the building

A person thinking A → B → C → D does it in silence and writes down **D**. They do not narrate
themselves. A model thinking A → B → C → D says *"having completed B, I will now proceed to C"* —
and then leaves the sentence in the delivered work.

These are not thoughts. They are **the record of a thought being assembled**:

| The scaffolding | What it is |
|---|---|
| "핵심은 ~라는 점이다" | announcing that a point is coming, instead of making it |
| "요약하자면 / In summary" | narrating a stage of the process |
| "단순히 A가 아니라 B이다" | the shape of a reasoning move, performed as content |
| "이는 세 가지 층위에서 살펴볼 수 있다" | promising structure instead of delivering it |
| "이 글에서는 ~를 다룬다" / "This slide shows…" | the text describing itself (meta-sentence) |
| "요청하신 내용을 정리하면" | echoing the prompt back as the first line |
| "위에서 살펴본 바와 같이" | referring to the process, not the substance |

A human writer builds scaffolding too — and then **takes it down in revision**. It is the thing you
delete on the second pass. The AI hands over the building with the scaffolding still bolted to it.

**The rule: write D.** If a sentence's only job is to tell the reader what the next sentence is
going to do, delete it and let the next sentence do it.

**Test:** delete the sentence. If nothing is lost, it was scaffolding. (Every pattern in the
detector's bank passes this test — that is the admission criterion for the bank.)

### Two habits to listen for in the notes

Read the notes aloud; these two are easier to hear than to see. Cut one only if no claim goes
with it:

- **The correction pair** — "This is not a failure of the algorithm. It is a reminder that the
  data matter." The first sentence denies something nobody said so that the second can arrive as a
  turn. Say the second.
- **The closing maxim** — a note that ends on a line built to be quoted ("Accuracy is where the
  conversation begins"). Once in a talk it is a choice; at the end of every third slide it is a
  rhythm the room hears. End on the fact, the number or the next step.

---

## 2. The furniture along the edges

The little words at the top and bottom of every slide: the all-caps eyebrow label, the
`2026 · NEUROGENETICS` brand footer, the section tag, the running theme.

**This project used to mandate them.** An earlier house style required an eyebrow on *every*
slide and a brand footer on *every* slide, and `nature_lancet.md` gave them fixed coordinates. We
were manufacturing the single most-cited visual tell and calling it house style.

They are gone as a default. What survives:

- **the page number** — someone in Q&A says "go back to twelve", and they are right to;
- **chrome on the title slide and the section dividers**, where an orienting label is doing work.

Everything else was there because a template said so, and the audience has never once needed it.

---

## 3. The same box, eight times

A person draws the shape the idea needs. A generator reaches for the shape it has — usually the
rounded rectangle — and repeats it until the slide is full.

If five things are genuinely parallel, say so **once**, in a table or a list. If they are not
parallel, the shapes should differ, because the ideas differ. A row of identical boxes with
different words in them is a list wearing a costume.

### The same headline, five times, is the same tell in words

Assertion headlines can be stamped from one mould as easily as boxes. An invented example: "Bus
route A runs late", "Bus route B runs late", "Bus route C runs late". By the third, the audience
knows the predicate of the next before the slide appears. Read the titles alone, in order, as one
list. Where consecutive titles share a predicate, keep them if the parallel is the comparison you
are making; otherwise give each the more specific thing it has to say, or make them one slide.

### A row of oversized numbers is the same tell without the boxes

Three or four large figures side by side, each over a small grey caption ("569 aspirates · 30
measurements · 3 classifiers"), is the dashboard tile with its border taken off. It is what a
generator reaches for when a slide of text looks empty, and a reader recognises it at once. One
number that is the finding, alone on its slide, is a different thing (the Key Finding layout).
If the slide needs something to look at, show the data: a few rows of the real table, or the
figure.

### The drop shadow under the box is part of the same tell

A card with a soft shadow under it is the default look of generated UI, and on an academic slide it
reads as one. It is also harder to remove than it looks:

```python
shape.shadow.inherit = False        # documented, honoured by PowerPoint — and not enough
```

That writes an empty `<a:effectLst/>` in `spPr`, which PowerPoint respects. **LibreOffice does not**:
it keeps rendering the theme's shape default through the `<a:effectRef idx="2">` in the `<p:style>`
block that `add_shape()` attaches. To actually turn the shadow off, **delete the `<p:style>`
element**, not just override the effect list. "I turned it off" and "it is off in the render" are
different claims, and only the second one is checkable — look at the render.

And fix the class, not the instance. Removing shadows from the shapes you added leaves the ones the
base deck already had: one sweep found 57 title hairlines and every panel and bar of the original
deck still carrying theirs.

---

## 4. Arrows are claims, and unlabelled arrows are arguments waiting to happen

> "How the elements of a diagram relate to each other is very important, and I have often seen one
> wrongly drawn arrow lead to utter chaos because everyone interpreted it differently."

An arrow asserts something: **causes**, **becomes**, **flows into**, **is compared with**,
**predicts**, **is a subset of**. Six different claims, one glyph. Draw it without a label and every
person in the room supplies their own verb — and they will not supply the same one.

**Label every arrow, or put a legend on the diagram saying what an arrow means here.** No exceptions
in a scientific talk.

---

## 5. Diagrams and plots are drawn as CODE, then inserted

This is the single highest-yield rule in this file, and it comes from someone who kept trying:

> "Using PPT tools agentically, or building it as a web page, fails almost 100% of the time. If
> anything raises the success rate, it seems to be having it draw every diagram and plot as 'code'
> with well-known tools (matplotlib and so on), and then telling it to insert the result as is."

So:

- **Plots** → matplotlib / R. Never hand-placed shapes pretending to be a chart.
- **Diagrams, flows, mechanisms** → matplotlib, or Graphviz DOT where the graph is the point
  (a DOT edge *has* to be written `A -> B [label="seeds along"]`, which forces the arrow to declare
  its meaning — the language will not let you draw rule 4's mistake).
- **Then insert the rendered PNG** (≥300 dpi) with `add_picture()`.

Drawing a diagram out of `python-pptx` autoshapes is how you get §3 and §4 at the same time. Do not
do it.

### Three mechanical rules for the render, because the code is not the picture

A diagram drawn as code is right in the coordinate system it was drawn in and wrong on the slide,
in three ways that keep recurring. None of them is a matter of taste.

**Keep the drawing off the canvas edge.** A box whose border sits *on* the figure boundary has its
stroke half-clipped by the render, and on the slide it does not look clipped — it looks like a box
missing a line. Leave an explicit inner margin and use `bbox_inches="tight"` with a pad. This is the
one to be least confident about catching by eye: in one deck a reader found a clipped right edge on
slide 33, and the guard written that afternoon immediately found a second one, on a different slide,
that nobody had seen.

**Put arrow labels inside the boxes when the gaps are tight.** A label dropped into the narrow space
between two boxes overlaps both of them. If the layout is tight, the label belongs on a second line
inside the box the arrow leaves.

**Back-calculate the font size from the size the diagram is placed at.** A figure drawn 11.6 in wide
and placed in an 11.7 in slot keeps its type size; the same figure drawn at 5.6 in and placed at
5.3 in does not — it shrinks with the image, and 13.5 pt in the figure arrives as 12 pt on the
slide, under the deck's own floor. `check_deck_budget`'s `TYPE_TOO_SMALL` reads text runs and cannot
see letters inside a raster, so a diagram is exactly where small type hides from the one check that
would object:

```
fig_fontsize >= floor_pt * (fig_width_in / display_width_in)
```

Compute it, do not eyeball it. Four diagrams in one deck were all below the floor while the deck
around them held it.

---

## 6. A vague brief produces a deck nobody can use — including you

> "Throw it a loose 'big topic' and tell it to make something, and you tend to get so-so material
> that neither I nor the audience understands. But if you write carefully for each slide, at the
> level of a narrative or a script, the deck seems to come out 70-80% the way you want."

70–80% is the ceiling **when the brief is a per-slide script**, and it is far below that when the
brief is a topic. This is why Phase 2 (Script) comes before Phase 3 (Slides) and is not optional:
**if there is no per-slide narrative, there is nothing to build from, and the deck will be generic
in exactly the way everyone can see.**

And be honest about what 70–80% means to the person giving the talk:

> "To an engineer, being 20% off is a disaster, so … the time it takes to adjust and rework that 20%
> is sometimes longer than making 100% of it yourself."

So the skill's job is **not** to hand over a finished deck. It is to do the mechanical work
faithfully — the layout, the Mac-compat XML, the fonts, the notes, the figure cropping — and to be
loud about the parts it is not confident in, rather than smoothing them over. A confidently wrong
diagram costs more than no diagram.

---

## 7. What the audience actually wants

> "More than you would think, audiences prefer a message that comes across well, even if it is only
> words on a blank page, to a deck that is visually beautiful."

If a choice ever comes down to *prettier* versus *clearer*, it is not a choice.

---

## The line this skill is trying to stay on

> "AI as a button or AI as a booster: the difference is enormous."

**Button:** topic in, deck out, nobody thought about anything, and everyone in the room can
tell.

**Booster:** you decide what each slide must prove; the tool builds it faithfully, draws
the figures as code, keeps the arrows honest, handles the XML that PowerPoint for Mac will otherwise
corrupt, and tells you where it is unsure.

This skill is built for the second one and will keep asking you for the thing only you have.
