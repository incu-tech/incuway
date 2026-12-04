# Shared changes (incu)

Testing only the feature you are writing is not validation when the diff also touches something another feature uses.

Read the **whole diff** against the base branch. That includes code, migrations, schema, policies, configuration, constants, copy, translations, and components — not only the feature's folder. A surface is shared when either is true:

- its path matches `shared.globs` in `.ways/testing.yaml`, or
- something else in the repo uses it: another screen imports the component, or another feature reads that table, column, config key, constant, or string.

For each shared surface, name the other consumers and the catalogs or tests that cover them. When the testing config exists, look them up with `testing_tools.py impact --grep` on the table, component, key, or string. Then run those tests, or the full unit and end-to-end commands from the Definition of Done.

A run filtered by path or by test name (`-g`, `--testNamePattern`, a single file) does not count. If those tests did not run, the summary says "not run" — never "green".

A file that only this feature uses is not a shared surface. After reading the diff, say "none". Do not skip the reading.
