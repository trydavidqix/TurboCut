# Contributing

Thank you for helping. Issues and pull requests are welcome in English or Portuguese.

## Report a problem

Open an [issue](https://github.com/trydavidqix/TurboCut/issues) with what you did, what you expected, what happened, and your
system. Remove keys, emails and account names from logs and pictures first. For a security problem, read [SECURITY.md](SECURITY.md).

## Change the code

1. Install TurboCut as in the [README](README.md#quick-start).
2. Make a branch and keep the change to one subject.
3. Add or update a test when behaviour changes. Tests use made-up data and never reach the network or a real account.
4. Run `python -m unittest discover -s tests -t .`
5. Open a pull request that says what changed and how you checked it. The tests also run there on Windows and Linux.

Interface text needs English and Brazilian Portuguese: add the translation to `studio/pt_BR.tsv`.

Never commit `.env`, `data/`, `ai.json`, tokens or browser profiles. For problems that also exist in
[PeakCut](https://github.com/haziqahmedqasmi/peakcut), please consider reporting them there too.
