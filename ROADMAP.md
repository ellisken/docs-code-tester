# Roadmap

This page describes where docs-code-tester is heading. For specific tasks, see the
[open issues](https://github.com/ellisken/docs-code-tester/issues).

## Now: Trustworthy results

You can act on a report without wading through false failures, and a CI job never passes by accident.

- The checker reports fewer false failures and catches modules that moved.
- Reports are short enough for an agent to read cheaply.
- Every supported language has tests, and they run on each pull request.

Track progress in the [Trustworthy results milestone](https://github.com/ellisken/docs-code-tester/milestone/1).

## Next: Fit into docs teams' workflows

A docs team can adopt the tool on a site that already has problems, and catch new ones in pull requests.

- Teams can mark known fragments and report only new failures.
- A GitHub Action points out broken samples on the pages that a pull request changes.
- The tool checks local folders and large sites quickly.

## Later: Cover more languages and mistakes

The tool catches more of the mistakes that readers run into.

- It checks method calls on objects, not only imported names.
- It compares two SDK versions and shows which samples an upgrade will break.
- It supports more languages and file formats.

## Suggest something

Have an idea, or a sample that the tool gets wrong?
[Open an issue](https://github.com/ellisken/docs-code-tester/issues/new) and include the sample, the
package version, and the result you expected. The [Future ideas](https://github.com/ellisken/docs-code-tester/issues/11)
issue lists what we're already considering.
