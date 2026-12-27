# `docs/`: two audiences

| Files | Reader | Language |
|---|---|---|
| `brief.md`, `architecture.md`, `data-notes.md`, `web-design-brief.md`, `work-packages/` | Agents building the system, and Selim preparing for the interview | English |
| `degerlendirme-raporu.md`, `tasarim-notu.md`, and `../README.md` | The company's graders | Turkish |

## Grader-facing documents

- **Written in Selim's voice:** first person, plain Turkish, technical terms in their usual English form (`prompt`, `few-shot`, `read-only`) where a Turkish engineer would say them that way.
- **First person is for choices and opinions** ("seçtim", "beklerim"). Hands-on work that Claude Code did (writing, measuring, reading answers) is told neutrally ("ölçüldü"), so nothing contradicts the README's AI-usage paragraph.
- **Decisions come with their reason and their cost.** "X yaptım çünkü Y; bedeli Z" is the sentence shape the graders are looking for. The reasons are in `architecture.md`; translate the argument, keep it short.
- **Numbers are copied from committed run files** under `eval/runs/`, with the run name beside them.
- **Known gaps are stated plainly** under "Bilinen eksikler". The brief says an honest gap list is valued above an unfinished solution presented as complete.
- **`tasarim-notu.md` fits one page:** at most 550 words, checked with a word count before you finish.
- **The README is verified by doing it:** clone into an empty directory, follow the steps exactly as written, and fix whatever did not work first time.

## Agent-facing documents

- `brief.md` wins over a work package when they disagree; tell Selim.
- `data-notes.md` is the single source for canonical SQL. Change the SQL there first, then in the prompt and the gold queries.
- `architecture.md` records decisions. When you make a design decision the document does not cover, add it to your work package's hand-off notes; Selim promotes the ones that matter.
