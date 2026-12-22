# Quality: tests and reviews

## Tests say what the product promises
A test is an example of a behaviour someone wants. Read alone, it should teach what the
product does. Few good ones beat many.

Before writing one, finish this sentence: "If this fails, Leo loses …". If the answer is
a function, a field or a line of code, don't write it.

- **Name the promise:** `test_a_worker_is_never_on_two_machines`, not `test_dispatch_loop`.
- **Go through the front door:** the CLI or the module's public functions. No private
  helpers, no mocks of our own code. A rewrite that keeps the behaviour keeps the tests.
- **Expected values come from outside the code:** worked out by hand from the factory
  data or a kb/04 decision, with the sum in a comment. Never copied from the output.
- **One test per promise,** with the example that would most likely expose a mistake.
  Add a case only if it can fail when the others pass.
- **Don't test** pydantic, argparse or Python, each spelling of a bad input, or exact
  wording. One bad file that gives a clear error covers "bad files are explained".
- **Properties for the engine:** rules that hold on every day (steps in order, nobody in
  two places, same seed same result) are checked over many seeded days in one test.

Usual size: 2 to 6 tests per story. More needs a reason in the PR. Deleting a test that
protects no promise is an improvement. A bug fix adds a test only if the broken promise
had none and a user could really meet the bug.

**Proof that a test works:** break the behaviour on purpose, see it fail, undo. The PR
says which breaks were tried. Clear `__pycache__` before and after: Python can keep
running the old version of a file you just changed.

## Reviewing a PR
The lead answers these by running the code, in this order, and stops at the first "no":

1. **Is it the right thing?** Say the goal in one sentence, then use the feature as Leo
   would. Does each acceptance criterion hold, seen and not only read?
2. **Is it correct?** Work out one non-trivial result by hand and compare. Try the input
   most likely to break it. Does it follow kb/04?
3. **Would the tests notice?** Break the main behaviour in one or two places: a test
   must fail, and its name must say what was lost. Remove tests that add nothing.
4. **Can Leo read it?** Could it be shorter? Is anything there that nobody asked for?
5. **Is it honest?** Do the PR text, docs and numbers claim only what was shown?

A finding needs an input that shows it. Ask for a fix if it breaks a promise or could
really happen in this project; otherwise mention it and move on.

## How Leo checks
Every PR has "See it work": one or two commands and what to expect. Then the test names,
which read as the list of promises, and the lead's verdict comment. `make check` runs
everything.
