---
description: "How code and commits are structured, in every language of this repo"
---

# Code structure

Kevin's standard: code is well structured, atomic and readable.

- **Well structured.** A module has one reason to change and a name that says what it holds. A
  file that mixes two roles (a base class and one concrete subclass, say) is split. Group by role
  as the Layout table in `CLAUDE.md` does, and update that table in the same PR as a move.
- **Small.** A function does one thing at one level and fits the limits in `python-style.md`.
  Extract a named helper instead of adding a comment that explains a block.
- **Self-documenting.** Names say what a thing is or does. A comment says why (a constraint, a
  source quirk, a past bug), never what the next line does. Never use `noqa` to hide a long
  function; split it, and delete the `noqa` when you touch the function.
- **Clear names.** Classes, functions, variables and constants are named in full, readable words
  for what they are or do (`station_coordinator`, not `sc`). No codes or abbreviations except ones
  the domain uses (`km`, `etag`, `url`). A module takes the name of what it holds. Keep a name
  that is a published contract: a unique id, an entity name, a config key or a source code.
- **No magic values.** A string or number with a meaning gets a named constant. HTTP header names
  and status codes come from a library, never typed as literals (`aiohttp.hdrs` and
  `http.HTTPStatus`). Check `const.py` for an existing constant before adding one.
- **Atomic commits.** One logical change per commit, with the tests and docs it needs, and the
  suite green at every commit. A pure move or rename is its own commit with no edits inside the
  moved code. A commit that touches more than about 25 files is only a move or a rename.
- **One topic per PR.** Refactors never change behaviour and say so in the PR. Stack dependent
  PRs as `docs-and-style.md` describes.
- **Refactor under test.** Run the tests before and after. Where a function has no test, pin its
  behaviour with one first.
